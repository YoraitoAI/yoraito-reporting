"""Accounts, sessions and roles for the budget-analysis app.

Modelled on reedai's login: salted PBKDF2 password hashes, **server-side sessions** (the cookie holds only a random token, so a
session can be revoked and a role change or disabled account takes effect at once), role-based permissions, and a lockout after
repeated failed sign-ins. Uses only the standard library and does not need ``yoraito_core``.

Roles
-----
=========  ===========================================================================
admin      everything, including managing users
approver   view, comment, approve / reject / reopen a report
preparer   view, edit data, comment, submit a report for review
viewer     view only
=========  ===========================================================================

Accounts live in ``users.json`` in the data folder. ``YORAITO_ADMIN_PASSWORD`` (and optionally ``YORAITO_ADMIN_USER``, default
``admin``) creates or updates the admin account at start-up. With no account at all nobody can sign in: there is deliberately no
"first visitor creates the admin" screen, because that would let whoever reaches the page first take over financial data.

Sessions are kept in memory: restarting the server signs everyone out.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
import uuid
from pathlib import Path

from .atomic import replace

ROLES = ("admin", "approver", "preparer", "viewer")
PERMISSIONS: dict[str, frozenset[str]] = {
    "view": frozenset(ROLES),
    "comment": frozenset({"admin", "approver", "preparer"}),
    "edit": frozenset({"admin", "preparer"}),
    "submit": frozenset({"admin", "preparer"}),
    "decide": frozenset({"admin", "approver"}),
    "users": frozenset({"admin"}),
}
ITERATIONS = 240_000
SESSION_TTL = 8 * 3600
MAX_FAILURES, LOCKOUT_SECONDS = 5, 300
MIN_PASSWORD = 8
_USERNAME = re.compile(r"^[A-Za-z0-9_.@-]{3,40}$")


class AuthError(ValueError):
    """A refused account operation (bad input, duplicate, last admin ...)."""


def can(role: str, permission: str) -> bool:
    return role in PERMISSIONS.get(permission, frozenset())


def permissions_for(role: str) -> list[str]:
    return sorted(p for p, roles in PERMISSIONS.items() if role in roles)


def hash_password(password: str, iterations: int | None = None) -> str:
    n = iterations or ITERATIONS
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, n)
    return f"pbkdf2_sha256${n}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, salt, expected = stored.split("$")
        if scheme != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), int(n))
        return hmac.compare_digest(digest, bytes.fromhex(expected))
    except (ValueError, TypeError):
        return False


class UserStore:
    """Accounts in a JSON file, written atomically."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self._lock = threading.RLock()

    def _read(self) -> dict[str, dict]:
        """The accounts. A missing file means no accounts yet; a damaged one is an **error**, never "empty": treating it as empty
        would let the next create or admin sync overwrite the file and silently delete every other account."""
        try:
            text = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return {}
        except OSError as exc:
            raise AuthError(f"The accounts file cannot be read ({exc}).") from None
        try:
            data = json.loads(text)
        except ValueError:
            data = None
        if not isinstance(data, dict):
            raise AuthError(f"The accounts file {self.path.name} is damaged. Restore it from a backup: it has NOT been overwritten.")
        return data

    def _write(self, users: dict[str, dict]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(f"{self.path.name}.{uuid.uuid4().hex}.tmp")
        tmp.write_text(json.dumps(users, indent=2, sort_keys=True), encoding="utf-8")
        replace(tmp, self.path)

    @staticmethod
    def _public(u: dict) -> dict:
        return {k: u[k] for k in ("username", "role", "created_at", "disabled")}

    def configured(self) -> bool:
        return bool(self._read())

    def get(self, username: str) -> dict | None:
        u = self._read().get((username or "").strip().lower())
        return self._public(u) if u else None

    def list(self) -> list[dict]:
        return sorted((self._public(u) for u in self._read().values()), key=lambda u: u["username"].lower())

    def _admins(self, users: dict[str, dict], excluding: str = "") -> int:
        return sum(1 for k, u in users.items() if u["role"] == "admin" and not u["disabled"] and k != excluding)

    def create(self, username: str, password: str, role: str) -> dict:
        username = (username or "").strip()
        if not _USERNAME.match(username):
            raise AuthError("Username must be 3-40 characters: letters, digits and _ . @ -")
        if len(password or "") < MIN_PASSWORD:
            raise AuthError(f"Password must be at least {MIN_PASSWORD} characters.")
        if role not in ROLES:
            raise AuthError(f"Role must be one of: {', '.join(ROLES)}.")
        with self._lock:
            users = self._read()
            if username.lower() in users:
                raise AuthError(f"The username {username!r} is already taken.")
            users[username.lower()] = {"username": username, "role": role, "hash": hash_password(password), "disabled": False,
                                       "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
            self._write(users)
            return self._public(users[username.lower()])

    _dummy: dict[int, str] = {}

    @classmethod
    def _dummy_hash(cls) -> str:
        """A hash with the SAME cost as a real one, verified when the username does not exist.

        A wrong username must take as long as a wrong password, or the response time tells an attacker which usernames exist.
        """
        if ITERATIONS not in cls._dummy:
            cls._dummy[ITERATIONS] = hash_password("not-a-real-password")
        return cls._dummy[ITERATIONS]

    def authenticate(self, username: str, password: str) -> dict | None:
        u = self._read().get((username or "").strip().lower())
        ok = verify_password(password or "", u["hash"] if u else self._dummy_hash())
        return self._public(u) if (u and ok and not u["disabled"]) else None

    def update(self, username: str, *, role: str | None = None, disabled: bool | None = None, password: str | None = None) -> dict:
        key = (username or "").strip().lower()
        with self._lock:
            users = self._read()
            if key not in users:
                raise AuthError(f"No such user: {username!r}.")
            u = users[key]
            if role is not None:
                if role not in ROLES:
                    raise AuthError(f"Role must be one of: {', '.join(ROLES)}.")
                if u["role"] == "admin" and role != "admin" and self._admins(users, key) == 0:
                    raise AuthError("There must be at least one active admin.")
                u["role"] = role
            if disabled is not None:
                if disabled and u["role"] == "admin" and self._admins(users, key) == 0:
                    raise AuthError("There must be at least one active admin.")
                u["disabled"] = bool(disabled)
            if password is not None:
                if len(password) < MIN_PASSWORD:
                    raise AuthError(f"Password must be at least {MIN_PASSWORD} characters.")
                u["hash"] = hash_password(password)
            self._write(users)
            return self._public(u)

    def delete(self, username: str) -> None:
        key = (username or "").strip().lower()
        with self._lock:
            users = self._read()
            if key not in users:
                raise AuthError(f"No such user: {username!r}.")
            if users[key]["role"] == "admin" and self._admins(users, key) == 0:
                raise AuthError("There must be at least one active admin.")
            del users[key]
            self._write(users)

    def ensure_admin(self, username: str, password: str) -> None:
        """Make the environment's admin account exist with that password (the environment is the source of truth)."""
        with self._lock:
            if self.get(username) is None:
                self.create(username, password, "admin")
            else:
                self.update(username, role="admin", disabled=False, password=password)


class SessionStore:
    """Random opaque tokens held in memory; the role is looked up fresh on every request."""

    def __init__(self, users: UserStore, ttl: int = SESSION_TTL) -> None:
        self.users, self.ttl, self._s, self._lock = users, ttl, {}, threading.Lock()

    def create(self, username: str) -> str:
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._s[token] = {"username": username, "exp": time.time() + self.ttl}
        return token

    def resolve(self, token: str | None) -> dict | None:
        if not token:
            return None
        with self._lock:
            s = self._s.get(token)
            if s and s["exp"] < time.time():
                del self._s[token]
                s = None
        if not s:
            return None
        user = self.users.get(s["username"])
        if not user or user["disabled"]:
            self.revoke(token)
            return None
        return user

    def revoke(self, token: str | None) -> None:
        with self._lock:
            self._s.pop(token or "", None)

    def revoke_user(self, username: str) -> None:
        with self._lock:
            for t in [t for t, s in self._s.items() if s["username"].lower() == username.lower()]:
                del self._s[t]


class Throttle:
    """Lock a (client, username) pair out for a while after repeated failed sign-ins."""

    def __init__(self, limit: int = MAX_FAILURES, window: int = LOCKOUT_SECONDS) -> None:
        self.limit, self.window, self._f, self._lock = limit, window, {}, threading.Lock()

    def blocked_for(self, key: str) -> int:
        now = time.time()
        with self._lock:
            fails = [t for t in self._f.get(key, []) if now - t < self.window]
            self._f[key] = fails
            return int(self.window - (now - fails[0])) + 1 if len(fails) >= self.limit else 0

    def try_acquire(self, key: str) -> int:
        """Check and record in ONE step: 0 if this attempt may go ahead (and it is counted), else the seconds to wait.

        Doing the check and the recording separately lets many parallel guesses all pass the check before any is counted.
        """
        now = time.time()
        with self._lock:
            fails = [t for t in self._f.get(key, []) if now - t < self.window]
            if len(fails) >= self.limit:
                self._f[key] = fails
                return int(self.window - (now - fails[0])) + 1
            fails.append(now)
            self._f[key] = fails
            return 0

    def failure(self, key: str) -> None:
        with self._lock:
            self._f.setdefault(key, []).append(time.time())

    def clear(self, key: str) -> None:
        with self._lock:
            self._f.pop(key, None)


class Auth:
    def __init__(self, root: Path) -> None:
        self.users = UserStore(root / "users.json")
        self.sessions = SessionStore(self.users)
        self.throttle = Throttle()                    # per client and username
        self.user_throttle = Throttle(limit=15)       # per username, whatever the client: a spread-out guesser still hits a wall
        password = os.environ.get("YORAITO_ADMIN_PASSWORD")
        if password:
            try:
                self.users.ensure_admin(os.environ.get("YORAITO_ADMIN_USER", "admin"), password)
            except AuthError as exc:               # e.g. password too short: say so instead of silently having no admin
                print(f"yoraito-reporting: admin account NOT created from the environment: {exc}")


_instances: dict[str, Auth] = {}
_instances_lock = threading.Lock()


def get_auth(root: Path) -> Auth:
    """One ``Auth`` per data folder (so each test, which has its own folder, gets its own accounts and sessions)."""
    key = str(Path(root).resolve())
    with _instances_lock:
        if key not in _instances:
            _instances[key] = Auth(Path(root))
        return _instances[key]


def main(argv: list[str] | None = None) -> int:
    """``python -m yoraito_reporting.auth create-user NAME --role admin`` (prompts for the password)."""
    import argparse
    import getpass

    parser = argparse.ArgumentParser(prog="yoraito-reporting-users")
    sub = parser.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("create-user")
    c.add_argument("username")
    c.add_argument("--role", choices=ROLES, default="viewer")
    sub.add_parser("list-users")
    args = parser.parse_args(argv)
    from yoraito_reporting.web.insights import data_folder
    store = get_auth(data_folder()).users
    try:
        if args.cmd == "list-users":
            for u in store.list():
                print(f"{u['username']:<24} {u['role']:<9} {'disabled' if u['disabled'] else ''}")
            return 0
        pw = os.environ.get("YORAITO_NEW_PASSWORD") or getpass.getpass("Password: ")
        store.create(args.username, pw, args.role)
        print(f"Created {args.role} {args.username!r}.")
        return 0
    except AuthError as exc:
        print(f"Error: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

"""Accounts, sessions, throttling and saved datasets (the building blocks behind the sign-in and the app's data)."""

import json
import time

import pytest

from yoraito_reporting import auth
from yoraito_reporting.auth import AuthError, SessionStore, Throttle, UserStore, can, hash_password, permissions_for, verify_password
from yoraito_reporting.datasets import DatasetError, DatasetStore, slugify


@pytest.fixture(autouse=True)
def fast_hashes(monkeypatch):
    monkeypatch.setattr(auth, "ITERATIONS", 1000)


# -- passwords ---------------------------------------------------------------------------------------------------

def test_password_hashes_are_salted_and_verify():
    a, b = hash_password("s3cret-pass"), hash_password("s3cret-pass")
    assert a != b and a.startswith("pbkdf2_sha256$")                      # a fresh salt every time
    assert verify_password("s3cret-pass", a) and not verify_password("s3cret-pasS", a)
    assert not verify_password("x", "garbage") and not verify_password("x", "md5$1$00$00") and not verify_password("x", "")


def test_a_tampered_hash_does_not_verify():
    h = hash_password("s3cret-pass")
    scheme, n, salt, digest = h.split("$")
    assert not verify_password("s3cret-pass", "$".join([scheme, n, salt, "0" * len(digest)]))


# -- users -------------------------------------------------------------------------------------------------------

@pytest.fixture
def users(tmp_path):
    return UserStore(tmp_path / "users.json")


def test_create_and_authenticate(users):
    assert not users.configured()
    u = users.create("Asha", "long-enough-pw", "preparer")
    assert u["username"] == "Asha" and u["role"] == "preparer" and "hash" not in u and users.configured()
    assert users.authenticate("asha", "long-enough-pw")["username"] == "Asha"             # usernames are case-insensitive
    assert users.authenticate("Asha", "wrong-password") is None and users.authenticate("nobody", "long-enough-pw") is None


def test_the_file_never_holds_a_plaintext_password(users, tmp_path):
    users.create("Asha", "long-enough-pw", "viewer")
    assert "long-enough-pw" not in (tmp_path / "users.json").read_text()


@pytest.mark.parametrize("name, pw, role, message", [("ab", "long-enough-pw", "viewer", "Username"), ("a b c", "long-enough-pw", "viewer", "Username"),
                                                     ("asha", "short", "viewer", "at least 8"), ("asha", "long-enough-pw", "boss", "Role")])
def test_create_validation(users, name, pw, role, message):
    with pytest.raises(AuthError, match=message):
        users.create(name, pw, role)


def test_duplicate_usernames_are_refused_whatever_the_case(users):
    users.create("Asha", "long-enough-pw", "viewer")
    with pytest.raises(AuthError, match="already taken"):
        users.create("ASHA", "long-enough-pw", "viewer")


def test_disabled_accounts_cannot_sign_in(users):
    users.create("root", "long-enough-pw", "admin")
    users.create("asha", "long-enough-pw", "viewer")
    users.update("asha", disabled=True)
    assert users.authenticate("asha", "long-enough-pw") is None
    users.update("asha", disabled=False)
    assert users.authenticate("asha", "long-enough-pw")


def test_the_last_active_admin_cannot_be_removed_demoted_or_disabled(users):
    users.create("root", "long-enough-pw", "admin")
    for call in (lambda: users.update("root", role="viewer"), lambda: users.update("root", disabled=True), lambda: users.delete("root")):
        with pytest.raises(AuthError, match="at least one active admin"):
            call()
    users.create("root2", "long-enough-pw", "admin")
    users.update("root", role="viewer")                                       # fine once another admin exists
    assert users.get("root")["role"] == "viewer"


def test_password_change_and_unknown_user(users):
    users.create("asha", "long-enough-pw", "viewer")
    users.update("asha", password="another-long-pw")
    assert users.authenticate("asha", "long-enough-pw") is None and users.authenticate("asha", "another-long-pw")
    with pytest.raises(AuthError, match="at least 8"):
        users.update("asha", password="short")
    with pytest.raises(AuthError, match="No such user"):
        users.update("ghost", role="viewer")


def test_ensure_admin_creates_then_resyncs_the_password(users):
    users.ensure_admin("admin", "first-password")
    assert users.authenticate("admin", "first-password")
    users.update("admin", disabled=False)
    users.ensure_admin("admin", "second-password")                            # the environment is the source of truth
    assert users.authenticate("admin", "second-password") and users.authenticate("admin", "first-password") is None


def test_a_damaged_accounts_file_is_an_error_and_is_never_overwritten(users, tmp_path):
    users.create("root", "long-enough-pw", "admin")
    path = tmp_path / "users.json"
    path.write_text("{not json")
    for call in (users.list, users.configured, lambda: users.create("new", "long-enough-pw", "viewer"), lambda: users.ensure_admin("root", "another-long-pw")):
        with pytest.raises(AuthError, match="damaged"):
            call()
    assert path.read_text() == "{not json"                                   # nothing wrote over it: the other accounts can be restored
    path.write_text("[1, 2]")
    with pytest.raises(AuthError, match="damaged"):
        users.list()
    assert UserStore(tmp_path / "missing.json").list() == []                 # a file that does not exist yet simply means no accounts


def test_roles_and_permissions():
    assert can("admin", "users") and not can("approver", "users") and not can("viewer", "comment")
    assert can("preparer", "edit") and can("preparer", "submit") and not can("preparer", "decide")
    assert can("approver", "decide") and not can("approver", "edit") and all(can(r, "view") for r in auth.ROLES)
    assert permissions_for("viewer") == ["view"] and "decide" in permissions_for("approver")


# -- sessions ----------------------------------------------------------------------------------------------------

def test_sessions_resolve_expire_and_revoke(users):
    users.create("asha", "long-enough-pw", "viewer")
    s = SessionStore(users)
    t = s.create("asha")
    assert len(t) >= 40 and s.resolve(t)["username"] == "asha" and s.resolve("nope") is None and s.resolve(None) is None
    s.revoke(t)
    assert s.resolve(t) is None
    assert SessionStore(users, ttl=-1).resolve(SessionStore(users, ttl=-1).create("asha")) is None


def test_a_role_change_or_disabling_takes_effect_immediately(users):
    users.create("root", "long-enough-pw", "admin")
    users.create("asha", "long-enough-pw", "viewer")
    s = SessionStore(users)
    t = s.create("asha")
    users.update("asha", role="approver")
    assert s.resolve(t)["role"] == "approver"                                 # looked up fresh, not frozen in the cookie
    users.update("asha", disabled=True)
    assert s.resolve(t) is None


def test_revoke_user_signs_out_every_device(users):
    users.create("asha", "long-enough-pw", "viewer")
    s = SessionStore(users)
    a, b = s.create("asha"), s.create("asha")
    s.revoke_user("ASHA")
    assert s.resolve(a) is None and s.resolve(b) is None


# -- throttle ----------------------------------------------------------------------------------------------------

def test_lockout_after_repeated_failures_and_recovery(monkeypatch):
    t = Throttle(limit=3, window=60)
    assert t.blocked_for("k") == 0
    for _ in range(3):
        t.failure("k")
    assert 0 < t.blocked_for("k") <= 61 and t.blocked_for("other") == 0
    t.clear("k")
    assert t.blocked_for("k") == 0
    for _ in range(3):
        t.failure("k")
    later = time.time() + 61
    monkeypatch.setattr(time, "time", lambda: later)                           # the window passes
    assert t.blocked_for("k") == 0


# -- datasets ----------------------------------------------------------------------------------------------------

SAMPLE = {"title": "Acme", "client_name": "Acme Ltd", "lines": [{"line": "Sales", "section": "income", "actual": 1, "budget": 1}]}


@pytest.fixture
def ds(tmp_path):
    return DatasetStore(tmp_path)


def test_first_start_seeds_an_active_sample(ds):
    assert ds.list() == [] and ds.active_id() is None
    assert ds.ensure_seeded(lambda: SAMPLE) == "sample"
    rec = ds.get("sample")
    assert rec["demo"] is True and rec["title"] == "Acme Ltd (sample data)" and ds.active_id() == "sample"
    assert ds.ensure_seeded(lambda: pytest.fail("must not seed twice")) == "sample"


def test_create_makes_unique_slugs_and_save_clears_the_demo_flag(ds):
    ds.ensure_seeded(lambda: SAMPLE)
    a, b = ds.create("My Report!", SAMPLE), ds.create("My Report!", SAMPLE)
    assert a["id"] == "my-report" and b["id"] == "my-report-2" and slugify("") == "dataset" and slugify("Ünï Cödé 2026") == "n-c-d-2026"
    rec = ds.save("sample", {**SAMPLE, "lines": []}, title="Mine now")
    assert rec["demo"] is False and ds.get("sample")["title"] == "Mine now"


def test_activate_delete_rules(ds):
    ds.ensure_seeded(lambda: SAMPLE)
    other = ds.create("Other", SAMPLE)["id"]
    ds.activate(other)
    assert ds.active_id() == other
    with pytest.raises(DatasetError, match="active dataset"):
        ds.delete(other)
    ds.delete("sample")
    with pytest.raises(DatasetError, match="No dataset"):
        ds.get("sample")
    (ds.dir / "_active.json").unlink()                                        # no active pointer, and only one dataset left
    with pytest.raises(DatasetError, match="at least one"):
        ds.delete(other)


def test_ids_are_validated_so_a_path_can_never_escape_the_folder(ds):
    for bad in ("../x", "a/b", "A", "", "x" * 61, ".hidden"):
        with pytest.raises(DatasetError):
            ds.get(bad)


def test_a_damaged_file_does_not_break_the_list(ds, tmp_path):
    ds.ensure_seeded(lambda: SAMPLE)
    (tmp_path / "datasets" / "broken.json").write_text("{nope")
    assert [d["id"] for d in ds.list()] == ["sample"]


def test_list_summarises_without_loading_the_data(ds):
    ds.ensure_seeded(lambda: {**SAMPLE, "months": ["Jun-26"]})
    d = ds.list()[0]
    assert d == {"id": "sample", "title": "Acme Ltd (sample data)", "updated_at": d["updated_at"], "demo": True, "lines": 1, "months": ["Jun-26"]}
    assert json.loads((ds.dir / "_active.json").read_text()) == {"id": "sample"}

"""The one local user of this app.

yoraito-reporting is a single-user app: your data stays on your computer and there are no accounts, passwords, sessions or
roles to manage. Everything the old multi-user build did per role is now simply allowed for the one local user. The name is
only a label that the review / sign-off log records as the person who acted: the name you sign in to this computer with, or
``YORAITO_USER`` when it is set.

Because there is no sign-in, keep the server on your own machine: ``yoraito-reporting serve`` listens on 127.0.0.1 by default,
and the API refuses state-changing requests that another website's page tries to make (see ``web/insights.py``).
"""

from __future__ import annotations

import getpass
import os

PERMISSIONS = ("comment", "decide", "edit", "submit", "view")


def _computer_user() -> str:
    try:
        return getpass.getuser().strip()
    except Exception:                                    # no login name available (some containers and services)
        return ""


def local_user() -> dict:
    name = ((os.environ.get("YORAITO_USER") or "").strip() or _computer_user())[:40] or "me"
    return {"username": name, "role": "owner", "permissions": list(PERMISSIONS)}

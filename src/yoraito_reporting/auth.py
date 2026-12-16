"""The one local user of this app.

yoraito-reporting is a single-user app: your data stays on your computer and there are no accounts, passwords, sessions or
roles to manage. Everything the old multi-user build did per role is now simply allowed for the one local user. The name is
only a label that the review / sign-off log records as the person who acted (set ``YORAITO_USER`` to change it).

Because there is no sign-in, keep the server on your own machine: ``yoraito-reporting serve`` listens on 127.0.0.1 by default,
and the API refuses state-changing requests that another website's page tries to make (see ``web/insights.py``).
"""

from __future__ import annotations

import os

PERMISSIONS = ("comment", "decide", "edit", "submit", "view")


def local_user() -> dict:
    name = (os.environ.get("YORAITO_USER") or "").strip()[:40] or "me"
    return {"username": name, "role": "owner", "permissions": list(PERMISSIONS)}

"""Share access: share reports with anyone over email, view-only access."""

from __future__ import annotations

from typing import Any


def share_report_email(report_id: str, emails: list[str], role: str = "viewer",
                      message: str = "") -> dict[str, Any]:
    return {"report_id": report_id, "emails": emails, "role": role, "message": message,
            "shared": True, "share_link": f"/reports/{report_id}?token=shared"}


def view_only_access(report_id: str, user_id: str) -> dict[str, Any]:
    return {"report_id": report_id, "user_id": user_id, "access": "view_only", "granted": True}
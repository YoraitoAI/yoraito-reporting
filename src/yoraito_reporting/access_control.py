"""Access control: granular permissions for reports."""

from __future__ import annotations

from typing import Any

ROLES = {
    "owner": {"view", "edit", "publish", "delete", "share", "manage"},
    "editor": {"view", "edit", "comment"},
    "viewer": {"view"},
    "commenter": {"view", "comment"},
    "admin": {"view", "edit", "publish", "delete", "share", "manage", "admin"},
}


def has_permission(role: str, permission: str) -> bool:
    return permission in ROLES.get(role, set())


def check_permission(role: str, permission: str) -> None:
    if not has_permission(role, permission):
        raise PermissionError(f"role {role!r} lacks permission {permission!r}")


def share_report(report_id: str, user_id: str, role: str = "viewer") -> dict[str, Any]:
    return {"report_id": report_id, "user_id": user_id, "role": role, "shared": True}


def list_permissions(role: str) -> set[str]:
    return ROLES.get(role, set())
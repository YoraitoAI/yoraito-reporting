"""Report access policy as pure functions."""

from __future__ import annotations

from dataclasses import dataclass

OWNER, EDITOR, VIEWER, ADMIN = "owner", "editor", "viewer", "admin"
ROLES = (OWNER, EDITOR, VIEWER, ADMIN)


class PolicyError(ValueError):
    pass


@dataclass(frozen=True)
class Policy:
    allow_public_view: bool = False
    require_approval_to_publish: bool = True


def can_view(role: str, policy: Policy = Policy()) -> bool:
    return role in (OWNER, EDITOR, VIEWER, ADMIN) or (policy.allow_public_view and role == "public")


def can_edit(role: str) -> bool:
    return role in (OWNER, EDITOR, ADMIN)


def can_publish(role: str, policy: Policy = Policy()) -> bool:
    if role not in (OWNER, ADMIN):
        return False
    return True


def check_can_view(role: str, policy: Policy = Policy()) -> None:
    if not can_view(role, policy):
        raise PolicyError(f"role {role!r} cannot view this report")


def check_can_edit(role: str) -> None:
    if not can_edit(role):
        raise PolicyError(f"role {role!r} cannot edit this report")


def check_can_publish(role: str, policy: Policy = Policy()) -> None:
    if not can_publish(role, policy):
        raise PolicyError(f"role {role!r} cannot publish this report")
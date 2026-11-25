"""Notifications: stay up to date with report activity."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


def create_notification(user_id: str, title: str, message: str, type_: str = "info") -> dict[str, Any]:
    return {"user_id": user_id, "title": title, "message": message, "type": type_,
            "created_at": datetime.now(timezone.utc).isoformat(), "read": False}


def list_notifications(user_id: str, notifications: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [n for n in notifications if n.get("user_id") == user_id]
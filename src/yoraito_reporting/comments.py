"""Comments: allow team/clients to add comments to reports."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from .events import EventLog


def add_comment(report_id: str, user_id: str, text: str, log: EventLog | None = None) -> dict[str, Any]:
    comment = {"report_id": report_id, "user_id": user_id, "text": text,
               "created_at": datetime.now(timezone.utc).isoformat()}
    if log:
        log.append("comment_added", report_id, user_id, {"text": text})
    return comment


def list_comments(report_id: str, log: EventLog | None = None) -> list[dict[str, Any]]:
    if not log:
        return []
    return [e for e in log.read(report_id) if e.get("type") == "comment_added"]
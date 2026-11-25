"""Scheduled reports: schedule creation and delivery of timely reports."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


def schedule_report(report_id: str, schedule: str, recipients: list[str] | None = None,
                   format_: str = "pdf") -> dict[str, Any]:
    return {"report_id": report_id, "schedule": schedule, "recipients": recipients or [],
            "format": format_, "created_at": datetime.now(timezone.utc).isoformat(),
            "status": "scheduled", "next_run": None}


def list_scheduled(reports: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [r for r in reports if r.get("status") == "scheduled"]
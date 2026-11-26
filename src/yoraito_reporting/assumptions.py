"""Assumptions: add notes to forecasts/explanations."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


def add_assumption(key: str, note: str, value: Any = None) -> dict[str, Any]:
    return {"key": key, "note": note, "value": value,
            "created_at": datetime.now(timezone.utc).isoformat()}


def list_assumptions(assumptions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return assumptions
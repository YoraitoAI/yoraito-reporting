"""Presentation mode: share reports on the big screen."""

from __future__ import annotations

from typing import Any


def presentation_mode(report: dict[str, Any], slides: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    return {"report_id": report.get("id"), "title": report.get("title"),
            "slides": slides or [], "mode": "presentation", "fullscreen": True}
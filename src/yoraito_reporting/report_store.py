"""Report store: save/load report definitions as JSON files."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .paths import data_root


def _reports_dir() -> Path:
    d = data_root() / "reports"
    d.mkdir(parents=True, exist_ok=True)
    return d


def save_report(report_id: str, data: dict[str, Any]) -> Path:
    path = _reports_dir() / f"{report_id}.json"
    path.write_text(json.dumps(data, indent=2, default=str))
    return path


def load_report(report_id: str) -> dict[str, Any] | None:
    path = _reports_dir() / f"{report_id}.json"
    if not path.exists():
        return None
    return json.loads(path.read_text())


def list_reports() -> list[str]:
    return [p.stem for p in _reports_dir().glob("*.json")]


def delete_report(report_id: str) -> bool:
    path = _reports_dir() / f"{report_id}.json"
    if path.exists():
        path.unlink()
        return True
    return False
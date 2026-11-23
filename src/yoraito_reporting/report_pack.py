"""Markdown + JSON report pack."""

from __future__ import annotations

import json
from datetime import datetime, timezone


def build(title: str, values: dict[str, object], kpis: list[dict]) -> dict:
    return {
        "title": title,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "values": values,
        "kpis": kpis,
    }


def to_markdown(pack: dict) -> str:
    lines = [f"# {pack['title']}", "", f"Generated: {pack['generated_at']}", "", "## KPIs", ""]
    for k in pack.get("kpis", []):
        lines.append(f"- **{k.get('name', k.get('code'))}**: {k.get('value')}")
    return "\n".join(lines)


def to_json(pack: dict) -> str:
    return json.dumps(pack, indent=2, default=str)
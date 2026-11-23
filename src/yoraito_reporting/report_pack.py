"""Markdown + JSON report pack, derived from supplied data (no AI numbers)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any


def build(title: str, values: dict[str, Any], kpis: list[dict] | None = None,
          evidence: dict[str, Any] | None = None) -> dict:
    return {
        "title": title,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "values": values or {},
        "kpis": kpis or [],
        "evidence": evidence or {},
    }


def to_markdown(pack: dict) -> str:
    lines = [f"# {pack.get('title', 'Report Pack')}", "",
             f"Generated: {pack.get('generated_at', '')}", "", "## Values", ""]
    for k, v in (pack.get("values") or {}).items():
        lines.append(f"- **{k}**: {v}")
    lines += ["", "## KPIs", ""]
    for k in (pack.get("kpis") or []):
        lines.append(f"- **{k.get('name', k.get('code'))}**: {k.get('value')}")
    if pack.get("evidence"):
        lines += ["", "## Evidence", ""]
        for k, v in (pack.get("evidence") or {}).items():
            lines.append(f"- {k}: {v}")
    return "\n".join(lines)


def to_json(pack: dict) -> str:
    return json.dumps(pack, indent=2, default=str)


def from_kpis(title: str, kpis: list[dict], values: dict[str, Any] | None = None) -> dict:
    return build(title, values or {}, kpis=kpis)
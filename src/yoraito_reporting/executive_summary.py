"""Auto-generated executive summary from financial data."""

from __future__ import annotations

from decimal import Decimal


def generate(values: dict[str, object]) -> str:
    rev = Decimal(str(values.get("revenue", 0)))
    ni = Decimal(str(values.get("net_income", 0)))
    gm = Decimal(str(values.get("gross_margin", 0))) if "gross_margin" in values else None
    lines = ["Executive Summary", "=================", f"Revenue: {rev}", f"Net Income: {ni}"]
    if gm is not None:
        lines.append(f"Gross Margin: {gm}")
    return "\n".join(lines)
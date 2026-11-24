"""Profitability analysis: margins, breakeven, margin of safety."""

from __future__ import annotations

from decimal import Decimal
from typing import Any


def profitability_summary(values: dict[str, Any]) -> dict[str, Any]:
    revenue = Decimal(str(values.get("revenue", 0)))
    cogs = Decimal(str(values.get("cogs", 0)))
    opex = Decimal(str(values.get("operating_expenses", 0)))
    gp = revenue - cogs
    ni = revenue - cogs - opex
    return {
        "revenue": revenue,
        "cogs": cogs,
        "gross_profit": gp,
        "gross_margin_pct": (gp / revenue * 100) if revenue else None,
        "operating_expenses": opex,
        "net_income": ni,
        "net_margin_pct": (ni / revenue * 100) if revenue else None,
        "operating_margin_pct": ((revenue - cogs - opex) / revenue * 100) if revenue else None,
    }


def breakeven(fixed_costs: Decimal, contribution_margin_ratio: Decimal) -> Decimal | None:
    if contribution_margin_ratio == 0:
        return None
    return fixed_costs / contribution_margin_ratio


def margin_of_safety(actual_sales: Decimal, breakeven_sales: Decimal) -> Decimal:
    return actual_sales - breakeven_sales


def margin_of_safety_pct(actual_sales: Decimal, breakeven_sales: Decimal) -> Decimal | None:
    if actual_sales == 0:
        return None
    return (actual_sales - breakeven_sales) / actual_sales * 100
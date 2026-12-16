"""Three-way cash flow forecasting: P&L, Balance Sheet, Cash Flow."""

from __future__ import annotations

from decimal import Decimal
from typing import Any


def forecast_pl(values: dict[str, Any], periods: int = 12) -> list[dict[str, Any]]:
    """Forecast P&L line items using linear trend per line."""
    revenue = Decimal(str(values.get("revenue", 0)))
    cogs = Decimal(str(values.get("cogs", 0)))
    opex = Decimal(str(values.get("operating_expenses", 0)))
    # simple: assume constant ratios
    cogs_ratio = (cogs / revenue) if revenue else Decimal("0.6")
    opex_ratio = (opex / revenue) if revenue else Decimal("0.2")
    # revenue growth assumption
    growth = Decimal(str(values.get("revenue_growth_pct", 5))) / 100
    result = []
    cur_rev = revenue
    for i in range(1, periods + 1):
        cur_rev = cur_rev * (1 + growth)
        cur_cogs = cur_rev * cogs_ratio
        cur_opex = cur_rev * opex_ratio
        ni = cur_rev - cur_cogs - cur_opex
        result.append({"period": f"F{i}", "revenue": cur_rev, "cogs": cur_cogs,
                       "operating_expenses": cur_opex, "net_income": ni})
    return result


def forecast_balance_sheet(pl_forecast: list[dict[str, Any]],
                          current_assets: Decimal = Decimal(0),
                          current_liabilities: Decimal = Decimal(0)) -> list[dict[str, Any]]:
    result = []
    ca = current_assets
    cl = current_liabilities
    for f in pl_forecast:
        ni = f["net_income"]
        ca = ca + ni
        result.append({"period": f["period"], "current_assets": ca,
                       "current_liabilities": cl, "net_income": ni})
    return result


def forecast_cash_flow(pl_forecast: list[dict[str, Any]],
                      capex: Decimal = Decimal(0)) -> list[dict[str, Any]]:
    result = []
    for f in pl_forecast:
        ocf = f["net_income"]  # simplified: NI as proxy for OCF
        result.append({"period": f["period"], "operating_cash_flow": ocf,
                       "capex": capex, "free_cash_flow": ocf - capex})
    return result


def three_way_forecast(values: dict[str, Any], periods: int = 12) -> dict[str, Any]:
    pl = forecast_pl(values, periods)
    bs = forecast_balance_sheet(pl, Decimal(str(values.get("current_assets", 0))),
                               Decimal(str(values.get("current_liabilities", 0))))
    cf = forecast_cash_flow(pl, Decimal(str(values.get("capex", 0))))
    return {"periods": periods, "pl": pl, "balance_sheet": bs, "cash_flow": cf}
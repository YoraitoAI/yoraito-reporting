"""Cash flow analysis: inflows, outflows, waterfall, runway."""

from __future__ import annotations

from decimal import Decimal
from typing import Any


def cash_flow_summary(values: dict[str, Any]) -> dict[str, Any]:
    operating = Decimal(str(values.get("operating_cash_flow", 0)))
    investing = Decimal(str(values.get("investing_cash_flow", 0)))
    financing = Decimal(str(values.get("financing_cash_flow", 0)))
    net = operating + investing + financing
    return {
        "operating": operating,
        "investing": investing,
        "financing": financing,
        "net_change": net,
        "beginning_cash": Decimal(str(values.get("beginning_cash", 0))),
        "ending_cash": Decimal(str(values.get("beginning_cash", 0))) + net,
    }


def cash_waterfall(values: dict[str, Any]) -> list[dict[str, Any]]:
    s = cash_flow_summary(values)
    return [
        {"label": "Beginning Cash", "value": s["beginning_cash"], "type": "start"},
        {"label": "Operating", "value": s["operating"], "type": "change"},
        {"label": "Investing", "value": s["investing"], "type": "change"},
        {"label": "Financing", "value": s["financing"], "type": "change"},
        {"label": "Ending Cash", "value": s["ending_cash"], "type": "end"},
    ]


def runway_months(cash: Decimal, monthly_burn: Decimal) -> Decimal | None:
    if monthly_burn == 0:
        return None
    return cash / monthly_burn


def days_cash_on_hand(cash: Decimal, daily_burn: Decimal) -> Decimal | None:
    if daily_burn == 0:
        return None
    return cash / daily_burn
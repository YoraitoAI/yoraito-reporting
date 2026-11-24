from decimal import Decimal
from yoraito_reporting.profitability import (profitability_summary, breakeven,
                                            margin_of_safety, margin_of_safety_pct)


def test_summary():
    s = profitability_summary({"revenue": 100, "cogs": 40, "operating_expenses": 20})
    assert s["gross_profit"] == Decimal("60")
    assert s["net_income"] == Decimal("40")
    assert s["gross_margin_pct"] == Decimal("60")


def test_breakeven():
    assert breakeven(Decimal("1000"), Decimal("0.4")) == Decimal("2500")
    assert breakeven(Decimal("1000"), Decimal("0")) is None


def test_margin_of_safety():
    assert margin_of_safety(Decimal("5000"), Decimal("3000")) == Decimal("2000")
    assert margin_of_safety_pct(Decimal("5000"), Decimal("3000")) is not None
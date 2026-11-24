from decimal import Decimal
from yoraito_reporting.cash_flow_analysis import (cash_flow_summary, cash_waterfall,
                                                  runway_months, days_cash_on_hand)


def test_summary():
    s = cash_flow_summary({"operating_cash_flow": 100, "investing_cash_flow": -20,
                           "financing_cash_flow": -10, "beginning_cash": 50})
    assert s["net_change"] == Decimal("70")
    assert s["ending_cash"] == Decimal("120")


def test_waterfall():
    w = cash_waterfall({"operating_cash_flow": 100, "investing_cash_flow": -20,
                        "financing_cash_flow": -10, "beginning_cash": 50})
    assert len(w) == 5


def test_runway():
    assert runway_months(Decimal("1000"), Decimal("200")) == Decimal("5")
    assert runway_months(Decimal("1000"), Decimal("0")) is None


def test_days():
    assert days_cash_on_hand(Decimal("1000"), Decimal("50")) == Decimal("20")
from decimal import Decimal
from yoraito_reporting.forecast_engine import (forecast_pl, forecast_balance_sheet,
                                               forecast_cash_flow, three_way_forecast)


def test_forecast_pl():
    pl = forecast_pl({"revenue": 100, "cogs": 40, "operating_expenses": 20}, periods=3)
    assert len(pl) == 3
    assert "net_income" in pl[0]


def test_three_way():
    r = three_way_forecast({"revenue": 100, "cogs": 40, "operating_expenses": 20}, periods=2)
    assert "pl" in r and "balance_sheet" in r and "cash_flow" in r
    assert len(r["pl"]) == 2
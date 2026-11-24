from decimal import Decimal
from yoraito_reporting.forecast import linear_forecast, forecast_series


def test_linear_forecast():
    vals = [Decimal(10), Decimal(12), Decimal(14)]
    fc = linear_forecast(vals, 2)
    assert len(fc) == 2
    assert fc[0] == Decimal("16")


def test_forecast_series():
    data = [{"period": "2026-01", "value": 10}, {"period": "2026-02", "value": 12}]
    res = forecast_series(data, 2)
    assert len(res) == 4
    assert res[-1].get("forecast") is True
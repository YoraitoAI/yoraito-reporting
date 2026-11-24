from decimal import Decimal
from yoraito_reporting.trend import (trend_analysis, moving_average, mom_growth,
                                    detect_anomalies, sort_series)


def test_sort_series():
    data = [{"period": "2026-02", "value": 2}, {"period": "2026-01", "value": 1}]
    s = sort_series(data)
    assert s[0]["period"] == "2026-01"


def test_moving_average():
    vals = [Decimal(1), Decimal(2), Decimal(3), Decimal(4)]
    ma = moving_average(vals, 2)
    assert ma[0] is None
    assert ma[1] == Decimal("1.5")
    assert ma[3] == Decimal("3.5")


def test_mom_growth():
    vals = [Decimal(100), Decimal(120), Decimal(108)]
    g = mom_growth(vals)
    assert g[0] is None
    assert g[1] == Decimal("20")
    assert g[2] is not None


def test_detect_anomalies():
    series = [Decimal(10)] * 9 + [Decimal(1000)]
    idx = detect_anomalies(series, z_threshold=1.5)
    assert 9 in idx


def test_trend_analysis():
    data = [{"period": f"2026-{i:02d}", "value": i * 10} for i in range(1, 13)]
    res = trend_analysis(data)
    assert len(res) == 12
    assert "ma_3m" in res[-1]
    assert "mom_pct" in res[-1]
    assert "yoy_pct" in res[-1]
    assert res[-1]["yoy_pct"] is None  # not enough periods


def test_trend_analysis_yoy():
    data = [{"period": f"2026-{i:02d}", "value": 100 + i} for i in range(1, 13)] + \
           [{"period": f"2027-{i:02d}", "value": 200 + i} for i in range(1, 13)]
    res = trend_analysis(data)
    assert res[-1]["yoy_pct"] is not None
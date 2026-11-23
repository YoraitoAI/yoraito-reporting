from yoraito_reporting.kpi_engine import compute_kpis
from yoraito_reporting.dashboard import dashboard_data


def test_compute_kpis():
    values = {"revenue": 100, "cogs": 60, "operating_expenses": 10,
              "total_assets": 200, "current_assets": 50, "current_liabilities": 25,
              "cash": 10, "total_liabilities": 40, "equity": 60, "ar": 20, "ap": 15}
    res = compute_kpis(values)
    assert res["revenue"] is not None
    assert res["gross_margin"] is not None


def test_dashboard_data():
    values = {"revenue": 100, "cogs": 60, "operating_expenses": 10,
              "total_assets": 200, "current_assets": 50, "current_liabilities": 25,
              "cash": 10, "total_liabilities": 40, "equity": 60, "ar": 20, "ap": 15}
    data = dashboard_data(values)
    assert len(data) >= 10
    assert any(d["code"] == "revenue" for d in data)
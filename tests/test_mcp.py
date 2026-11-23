from yoraito_reporting.mcp_server import kpi_dashboard, reporting_lineage
from yoraito_reporting.lineage import LineageStore, LineageRecord


def test_kpi_dashboard():
    res = kpi_dashboard({"revenue": 100, "cogs": 60, "operating_expenses": 10,
                        "total_assets": 200, "current_assets": 50, "current_liabilities": 25,
                        "cash": 10, "total_liabilities": 40, "equity": 60, "ar": 20, "ap": 15})
    assert len(res) >= 10


def test_lineage():
    store = LineageStore()
    store.record(LineageRecord(kpi_id="rev", period="2026-Q3", source_type="t", source_id="1"))
    res = reporting_lineage(store, "rev")
    assert len(res) == 1
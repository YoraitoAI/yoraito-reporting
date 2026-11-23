from yoraito_core.storage import SnapshotStore
from yoraito_reporting.ingest import ingest_rows
from yoraito_reporting.query import run_sql, available_datasets, run_sql_on_dataset


def test_ingest_and_query():
    from yoraito_reporting.paths import snapshot_root
    store = SnapshotStore(snapshot_root())
    rows = [{"tenant_id": "t1", "kpi_id": "k1", "code": "rev", "name": "Revenue",
             "formula": "revenue", "category": "profitability", "unit": "currency",
             "target": None, "threshold_green": None, "threshold_red": None,
             "source_ref": "test"}]
    ingest_rows(store, "t1", "kpi_definitions", rows)
    res = run_sql(store, "t1", "SELECT code, name FROM kpi_definitions")
    assert len(res) == 1
    assert res[0]["code"] == "rev"


def test_available_datasets():
    from yoraito_reporting.paths import snapshot_root
    store = SnapshotStore(snapshot_root())
    rows = [{"tenant_id": "t2", "kpi_id": "k2", "code": "x", "name": "X",
             "formula": "x", "category": "custom", "unit": "", "target": None,
             "threshold_green": None, "threshold_red": None, "source_ref": "t"}]
    ingest_rows(store, "t2", "kpi_definitions", rows)
    assert "kpi_definitions" in available_datasets(store, "t2")
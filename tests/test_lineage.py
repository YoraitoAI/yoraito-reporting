from yoraito_core.storage import SnapshotStore
from yoraito_reporting.lineage import LineageStore, LineageRecord
from yoraito_reporting.paths import snapshot_root


def test_record_and_query():
    store = LineageStore()
    store.record(LineageRecord(kpi_id="rev", period="2026-Q3", source_type="report_cell",
                              source_id="rc1", source_system="qbo"))
    recs = store.for_kpi("rev", "2026-Q3")
    assert len(recs) == 1
    assert recs[0].source_id == "rc1"


def test_all():
    store = LineageStore()
    store.record(LineageRecord(kpi_id="rev", period="2026-Q3", source_type="t", source_id="1"))
    assert len(store.all()) == 1


def test_persist_and_drill_down():
    snap = SnapshotStore(snapshot_root())
    ls = LineageStore()
    ls.record(LineageRecord(kpi_id="rev", period="2026-Q3", source_type="report_cell",
                            source_id="rc1", source_system="qbo"))
    ls.persist(snap, "t1")
    rows = LineageStore.drill_down(snap, "t1", "rev", "2026-Q3")
    assert len(rows) == 1
    assert rows[0]["source_id"] == "rc1"


def test_ingest_lineage():
    from yoraito_reporting.ingest import ingest_lineage
    snap = SnapshotStore(snapshot_root())
    ingest_lineage(snap, "t2", [{"tenant_id": "t2", "lineage_id": "l1", "kpi_id": "rev",
                                 "period": "2026-Q3", "source_type": "t", "source_id": "1",
                                 "source_ref": "r"}])
    rows = LineageStore.drill_down(snap, "t2", "rev")
    assert len(rows) == 1
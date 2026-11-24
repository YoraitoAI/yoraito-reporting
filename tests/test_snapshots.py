from yoraito_core.storage import SnapshotStore
from yoraito_reporting.events import EventLog
from yoraito_reporting.paths import events_path, snapshot_root
from yoraito_reporting.snapshots import sync, project


def test_project_empty():
    rows = project([], "t1")
    assert set(rows.keys()) == {"kpi_definitions", "saved_reports", "report_packs",
                               "report_lineage", "mis_mappings"}
    assert rows["saved_reports"] == []


def test_sync_creates_all_snapshots():
    log = EventLog(events_path())
    log.append("report_created", "r1", "alice", {"title": "Q3", "kind": "board_pack", "period": "2026-Q3"})
    store = SnapshotStore(snapshot_root())
    result = sync(store, "t1", log.read())
    assert set(result.keys()) == {"kpi_definitions", "saved_reports", "report_packs",
                                  "report_lineage", "mis_mappings"}
    for ds, (sid, created) in result.items():
        assert created is True


def test_sync_idempotent():
    log = EventLog(events_path())
    log.append("report_created", "r1", "alice", {"title": "Q3"})
    store = SnapshotStore(snapshot_root())
    sync(store, "t1", log.read())
    result2 = sync(store, "t1", log.read())
    for ds, (sid, created) in result2.items():
        assert created is False


def test_queryable_via_duckdb():
    log = EventLog(events_path())
    log.append("report_created", "r1", "alice", {"title": "Q3"})
    store = SnapshotStore(snapshot_root())
    sync(store, "t1", log.read())
    # kpi_definitions queryable
    rows = store.sql("t1", "SELECT COUNT(*) AS n FROM kpi_definitions").to_pylist()
    assert rows[0]["n"] == 51
    # saved_reports queryable
    rows = store.sql("t1", "SELECT title FROM saved_reports").to_pylist()
    assert rows[0]["title"] == "Q3"
    # empty datasets still queryable
    rows = store.sql("t1", "SELECT COUNT(*) AS n FROM report_packs").to_pylist()
    assert rows[0]["n"] == 0


def test_kpi_definitions_persisted():
    log = EventLog(events_path())
    store = SnapshotStore(snapshot_root())
    sync(store, "t1", log.read())
    infos, table = store.read_current("t1", "kpi_definitions")
    assert table.num_rows == 51
    codes = table.column("code").to_pylist()
    assert "revenue" in codes
    assert "gross_margin" in codes
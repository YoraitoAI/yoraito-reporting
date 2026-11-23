from yoraito_core.storage import SnapshotStore
from yoraito_reporting.events import EventLog
from yoraito_reporting.paths import events_path, snapshot_root
from yoraito_reporting.snapshots import sync, project


def test_project_empty():
    rows = project([], "t1")
    assert "saved_reports" in rows
    assert rows["saved_reports"] == []


def test_sync_creates_snapshots():
    log = EventLog(events_path())
    log.append("report_created", "r1", "alice", {"title": "Q3", "kind": "board_pack", "period": "2026-Q3"})
    store = SnapshotStore(snapshot_root())
    result = sync(store, "t1", log.read())
    assert "saved_reports" in result
    assert "kpi_definitions" in result
    sid, created = result["saved_reports"]
    assert created is True


def test_sync_idempotent():
    log = EventLog(events_path())
    log.append("report_created", "r1", "alice", {"title": "Q3"})
    store = SnapshotStore(snapshot_root())
    sync(store, "t1", log.read())
    result2 = sync(store, "t1", log.read())
    sid, created = result2["saved_reports"]
    assert created is False


def test_queryable():
    import duckdb
    log = EventLog(events_path())
    log.append("report_created", "r1", "alice", {"title": "Q3"})
    store = SnapshotStore(snapshot_root())
    sync(store, "t1", log.read())
    infos, table = store.read_current("t1", "saved_reports")
    assert table.num_rows == 1
    assert "title" in table.column_names
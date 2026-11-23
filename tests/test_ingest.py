from datetime import date

from yoraito_core.storage import SnapshotStore
from yoraito_reporting.ingest import ingest_trial_balance, ingest_report_cells
from yoraito_reporting.paths import snapshot_root
from yoraito_reporting.query import run_sql, available_periods


def test_ingest_trial_balance():
    store = SnapshotStore(snapshot_root())
    rows = [
        {"account_name": "Cash", "debit": 100, "credit": 0, "currency": "USD", "as_of": "2026-03-31"},
        {"account_name": "Revenue", "debit": 0, "credit": 200, "currency": "USD", "as_of": "2026-03-31"},
    ]
    ingest_trial_balance(store, "t1", rows, source_system="qbo")
    res = run_sql(store, "t1", "SELECT account_name, debit, credit FROM trial_balance")
    assert len(res) == 2
    names = {r["account_name"] for r in res}
    assert "Cash" in names and "Revenue" in names


def test_ingest_report_cells():
    store = SnapshotStore(snapshot_root())
    rows = [{"tenant_id": "t1", "source_system": "qbo", "report_name": "P&L", "report_key": "k",
             "row_index": 1, "row_kind": "data", "column_index": 1, "value_amount": 50,
             "source_ref": "test"}]
    ingest_report_cells(store, "t1", rows)
    res = run_sql(store, "t1", "SELECT value_amount FROM report_cells")
    assert len(res) == 1


def test_available_periods():
    store = SnapshotStore(snapshot_root())
    rows = [{"account_name": "Cash", "debit": 10, "credit": 0, "currency": "USD", "as_of": "2026-03-31"}]
    ingest_trial_balance(store, "t2", rows)
    periods = available_periods(store, "t2", "trial_balance")
    assert "2026-03-31" in periods
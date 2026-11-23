from datetime import date

from yoraito_core.storage import SnapshotStore
from yoraito_reporting.ingest import (ingest_trial_balance, ingest_report_cells,
                                     ingest_profit_and_loss, ingest_balance_sheet, ingest_aging)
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


def test_ingest_pnl():
    store = SnapshotStore(snapshot_root())
    rows = [{"row_label": "Revenue", "value_amount": 100, "currency": "USD"}]
    ingest_profit_and_loss(store, "t3", rows)
    res = run_sql(store, "t3", "SELECT row_label, value_amount FROM report_cells")
    assert len(res) == 1
    assert res[0]["row_label"] == "Revenue"


def test_ingest_balance_sheet():
    store = SnapshotStore(snapshot_root())
    rows = [{"row_label": "Cash", "value_amount": 50, "currency": "USD"}]
    ingest_balance_sheet(store, "t4", rows)
    res = run_sql(store, "t4", "SELECT row_label FROM report_cells")
    assert res[0]["row_label"] == "Cash"


def test_ingest_aging():
    store = SnapshotStore(snapshot_root())
    rows = [{"row_label": "AR 0-30", "value_amount": 25, "currency": "USD"}]
    ingest_aging(store, "t5", rows)
    res = run_sql(store, "t5", "SELECT row_label FROM report_cells")
    assert res[0]["row_label"] == "AR 0-30"


def test_foreign_currency_preserved():
    store = SnapshotStore(snapshot_root())
    rows = [{"tenant_id": "t7", "source_system": "qbo", "report_name": "P&L", "report_key": "k",
             "row_index": 1, "row_kind": "data", "column_index": 1, "currency": "EUR",
             "value_amount": 100, "source_ref": "t"}]
    ingest_report_cells(store, "t7", rows)
    res = run_sql(store, "t7", "SELECT currency, value_amount FROM report_cells")
    assert res[0]["currency"] == "EUR"
    assert res[0]["value_amount"] == 100


def test_cached_query():
    from yoraito_reporting.query import clear_cache
    store = SnapshotStore(snapshot_root())
    rows = [{"account_name": "Cash", "debit": 5, "credit": 0, "currency": "USD", "as_of": "2026-01-01"}]
    ingest_trial_balance(store, "t6", rows)
    r1 = run_sql(store, "t6", "SELECT COUNT(*) AS n FROM trial_balance")
    r2 = run_sql(store, "t6", "SELECT COUNT(*) AS n FROM trial_balance")
    assert r1 == r2
    clear_cache()
from yoraito_reporting.statements import (profit_and_loss, balance_sheet, cash_flow,
                                         statements_from_rows)


def test_statements_from_rows():
    rows = [{"row_label": "Revenue", "value_amount": 100, "row_kind": "data"},
            {"row_label": "Expenses", "value_amount": 40, "row_kind": "data"}]
    r = statements_from_rows(rows, "profit_and_loss")
    assert r["count"] == 2


def test_pnl_from_store():
    from yoraito_core.storage import SnapshotStore
    from yoraito_reporting.paths import snapshot_root
    store = SnapshotStore(snapshot_root())
    r = profit_and_loss(store, "nonexistent")
    assert r["type"] == "profit_and_loss"
from decimal import Decimal
from yoraito_core.storage import SnapshotStore
from yoraito_reporting.variance_engine import (compute_variances, persist_variances,
                                               aggregate_budget_vs_actuals)
from yoraito_reporting.paths import snapshot_root


def test_compute_variances():
    v = compute_variances("rev", "2026-01", Decimal("120"), budget=Decimal("100"),
                          prior_year=Decimal("90"), forecast=Decimal("115"))
    assert v["variance_budget"] == Decimal("20")
    assert v["variance_prior_year"] == Decimal("30")


def test_persist_variances():
    store = SnapshotStore(snapshot_root())
    rows = [compute_variances("rev", "2026-01", Decimal("120"), budget=Decimal("100"))]
    persist_variances(store, "t1", rows)
    res = store.sql("t1", "SELECT kpi_id, variance_budget FROM variances").to_pylist()
    assert len(res) == 1
    assert res[0]["kpi_id"] == "rev"


def test_aggregate():
    r = aggregate_budget_vs_actuals({"a": 10}, {"a": 8})
    assert r[0]["variance"] == Decimal("2")
from decimal import Decimal
from yoraito_reporting.bulk_edit import bulk_delete, bulk_move
from yoraito_reporting.portfolio import portfolio_view, monitor, identify, engage
from yoraito_reporting.consolidated_budgets import consolidate_budgets
from yoraito_reporting.consolidated_forecasting import consolidated_forecast
from yoraito_reporting.rolling_forecast import rolling_forecast
from yoraito_reporting.assumptions import add_assumption
from yoraito_reporting.adjustment_entries import add_adjustment, apply_adjustments
from yoraito_reporting.sidecar import export_sidecar, import_sidecar
from yoraito_core.storage import SnapshotStore
from yoraito_reporting.paths import snapshot_root
import tempfile, os


def test_bulk_delete():
    comps = [{"id": "a"}, {"id": "b"}]
    r = bulk_delete(comps, ["a"])
    assert len(r) == 1


def test_bulk_move():
    comps = [{"id": "a"}, {"id": "b"}, {"id": "c"}]
    r = bulk_move(comps, ["c"], "up")
    assert len(r) == 3


def test_portfolio():
    ents = {"A": {"revenue": 100}, "B": {"revenue": 200}}
    r = portfolio_view(ents, ["revenue"])
    assert r["count"] == 2
    assert "summary" in r


def test_monitor():
    ents = {"A": {"revenue": 50}, "B": {"revenue": 200}}
    r = monitor(ents, "revenue", 100)
    assert len(r) == 1


def test_identify():
    ents = {"A": {"revenue": 100}, "B": {"revenue": 200}}
    r = identify(ents, "revenue")
    assert r["best"]["entity"] == "B"


def test_engage():
    ents = {"A": {"revenue": 100}, "B": {"revenue": 200}}
    r = engage(ents, "revenue")
    assert len(r) == 2


def test_consolidated_budgets():
    r = consolidate_budgets({"A": {"rev": 100}, "B": {"rev": 200}})
    assert r["consolidated"]["rev"] == Decimal("300")


def test_consolidated_forecast():
    r = consolidated_forecast({"A": {"revenue": 100, "cogs": 40, "operating_expenses": 20}}, periods=2)
    assert "consolidated" in r


def test_rolling_forecast():
    r = rolling_forecast({"revenue": 100, "cogs": 40, "operating_expenses": 20}, periods=2)
    assert r["rolling"] is True


def test_assumptions():
    a = add_assumption("growth", "5% growth")
    assert a["key"] == "growth"


def test_sidecar():
    d = tempfile.mkdtemp()
    os.environ['YORAITO_REPORTING_HOME'] = d
    os.environ['YORAITO_HOME'] = d + '/y'
    store = SnapshotStore(snapshot_root())
    path = export_sidecar(store, "t1", "rev", "2026-01", d)
    assert path.exists()
    data = import_sidecar(path)
    assert data["kpi_id"] == "rev"
"""DuckDB query engine over the Parquet snapshot store."""

from __future__ import annotations

import yoraito_reporting.schemas  # noqa: F401
from yoraito_core.ledger import DATASETS
from yoraito_core.storage import SnapshotStore


def available_datasets(store: SnapshotStore, tenant_id: str) -> list[str]:
    return [d for d in DATASETS if store.current(tenant_id, d)]


_QUERY_CACHE: dict[tuple[str, str, str], list[dict]] = {}


def run_sql(store: SnapshotStore, tenant_id: str, sql: str, use_cache: bool = True) -> list[dict]:
    key = (tenant_id, sql, str(store.root))
    if use_cache and key in _QUERY_CACHE:
        return _QUERY_CACHE[key]
    table = store.sql(tenant_id, sql)
    result = table.to_pylist()
    if use_cache:
        _QUERY_CACHE[key] = result
    return result


def clear_cache() -> None:
    _QUERY_CACHE.clear()


def run_sql_on_dataset(store: SnapshotStore, tenant_id: str, dataset: str, sql: str) -> list[dict]:
    table = store.query(sql, tenant_id, dataset)
    return table.to_pylist()


def available_periods(store: SnapshotStore, tenant_id: str, dataset: str = "report_cells") -> list[str]:
    """Distinct period/as_of values available for a dataset (best-effort)."""
    for col in ("period", "as_of"):
        try:
            rows = store.sql(tenant_id, f"SELECT DISTINCT {col} AS v FROM {dataset} ORDER BY v")
            vals = [r.get("v") for r in rows.to_pylist() if r.get("v") is not None]
            if vals:
                return [str(v) for v in vals]
        except Exception:
            continue
    return []


def available_accounts(store: SnapshotStore, tenant_id: str) -> list[str]:
    try:
        rows = store.sql(tenant_id, "SELECT DISTINCT account_name FROM trial_balance ORDER BY account_name")
        return [r.get("account_name") for r in rows.to_pylist() if r.get("account_name")]
    except Exception:
        return []

def query(store, tenant_id, sql):
    return run_sql(store, tenant_id, sql)


def execute(store, tenant_id, sql):
    return run_sql(store, tenant_id, sql)

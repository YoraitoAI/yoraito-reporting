"""DuckDB query engine over the Parquet snapshot store."""

from __future__ import annotations

import yoraito_reporting.schemas  # noqa: F401
from yoraito_core.ledger import DATASETS
from yoraito_core.storage import SnapshotStore


def available_datasets(store: SnapshotStore, tenant_id: str) -> list[str]:
    return [d for d in DATASETS if store.current(tenant_id, d)]


def run_sql(store: SnapshotStore, tenant_id: str, sql: str) -> list[dict]:
    table = store.sql(tenant_id, sql)
    return table.to_pylist()


def run_sql_on_dataset(store: SnapshotStore, tenant_id: str, dataset: str, sql: str) -> list[dict]:
    table = store.query(sql, tenant_id, dataset)
    return table.to_pylist()
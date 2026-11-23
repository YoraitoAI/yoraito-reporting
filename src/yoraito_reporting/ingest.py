"""Data ingestion helpers: write rows into the snapshot store."""

from __future__ import annotations

import yoraito_reporting.schemas  # noqa: F401
from yoraito_core.ledger import to_table
from yoraito_core.storage import SnapshotStore


def ingest_report_cells(store: SnapshotStore, tenant_id: str, rows: list[dict]) -> None:
    table = to_table("report_cells", rows)
    store.write(tenant_id, "report_cells", table)


def ingest_rows(store: SnapshotStore, tenant_id: str, dataset: str, rows: list[dict]) -> None:
    table = to_table(dataset, rows)
    store.write(tenant_id, dataset, table)
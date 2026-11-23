"""Data ingestion helpers: write rows into the snapshot store."""

from __future__ import annotations

from datetime import date

from yoraito_core.ledger import to_table
from yoraito_core.storage import SnapshotStore

import yoraito_reporting.schemas  # noqa: F401


def ingest_rows(store: SnapshotStore, tenant_id: str, dataset: str, rows: list[dict]) -> None:
    table = to_table(dataset, rows)
    store.write(tenant_id, dataset, table)


def ingest_report_cells(store: SnapshotStore, tenant_id: str, rows: list[dict]) -> None:
    ingest_rows(store, tenant_id, "report_cells", rows)


def ingest_trial_balance(store: SnapshotStore, tenant_id: str, rows: list[dict],
                        source_system: str = "manual") -> None:
    """Ingest trial balance rows into the shared ``trial_balance`` dataset.

    Each row may provide ``as_of`` (date or ISO string), ``account_id``,
    ``account_name``, ``debit``, ``credit``, ``currency``, ``classification``,
    ``account_code``, ``account_type`` and ``source_ref``. Missing values are
    defaulted so callers can pass connector output or hand-built rows.
    """
    prepared = []
    for r in rows:
        as_of = r.get("as_of")
        if isinstance(as_of, str):
            as_of = date.fromisoformat(as_of[:10])
        prepared.append({
            "tenant_id": tenant_id,
            "source_system": r.get("source_system", source_system),
            "as_of": as_of,
            "account_id": r.get("account_id", r.get("account_name", "")),
            "account_code": r.get("account_code"),
            "account_name": r.get("account_name", ""),
            "account_type": r.get("account_type"),
            "classification": r.get("classification"),
            "debit": r.get("debit", 0),
            "credit": r.get("credit", 0),
            "currency": r.get("currency", "USD"),
            "source_ref": r.get("source_ref", f"ingest:{r.get('account_name', '')}"),
        })
    ingest_rows(store, tenant_id, "trial_balance", prepared)
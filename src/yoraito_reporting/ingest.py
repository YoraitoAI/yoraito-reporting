"""Data ingestion helpers: write rows into the snapshot store.

Supports the reports every Yoraito connector produces (trial balance, P&L,
balance sheet, AR/AP aging) by normalising them into the shared
``report_cells`` / ``trial_balance`` datasets.
"""

from __future__ import annotations

from datetime import date

from yoraito_core.ledger import to_table
from yoraito_core.storage import SnapshotStore
from yoraito_core.currency import normalize_currency

import yoraito_reporting.schemas  # noqa: F401


def ingest_rows(store: SnapshotStore, tenant_id: str, dataset: str, rows: list[dict]) -> None:
    table = to_table(dataset, rows)
    store.write(tenant_id, dataset, table)


# Generic aliases
ingest = ingest_rows
ingest_data = ingest_rows


def ingest_lineage(store: SnapshotStore, tenant_id: str, rows: list[dict]) -> None:
    ingest_rows(store, tenant_id, "report_lineage", rows)


def ingest_variances(store: SnapshotStore, tenant_id: str, rows: list[dict]) -> None:
    ingest_rows(store, tenant_id, "variances", rows)


def ingest_report_cells(store: SnapshotStore, tenant_id: str, rows: list[dict]) -> None:
    ingest_rows(store, tenant_id, "report_cells", rows)


# Backwards/alias names used by connectors and callers.
ingest_connector_report = ingest_report_cells
ingest_report = ingest_report_cells


def ingest_trial_balance(store: SnapshotStore, tenant_id: str, rows: list[dict],
                        source_system: str = "manual") -> None:
    """Ingest trial balance rows into the shared ``trial_balance`` dataset."""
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
            "currency": normalize_currency(r.get("currency", "USD")) or "USD",
            "source_ref": r.get("source_ref", f"ingest:{r.get('account_name', '')}"),
        })
    ingest_rows(store, tenant_id, "trial_balance", prepared)


def ingest_profit_and_loss(store: SnapshotStore, tenant_id: str, rows: list[dict],
                          source_system: str = "manual") -> None:
    """Ingest P&L report rows into ``report_cells`` (one row per line/column)."""
    prepared = _normalise_report_cells(tenant_id, rows, source_system, "ProfitAndLoss")
    ingest_report_cells(store, tenant_id, prepared)


ingest_pnl = ingest_profit_and_loss


def ingest_balance_sheet(store: SnapshotStore, tenant_id: str, rows: list[dict],
                        source_system: str = "manual") -> None:
    prepared = _normalise_report_cells(tenant_id, rows, source_system, "BalanceSheet")
    ingest_report_cells(store, tenant_id, prepared)


ingest_bs = ingest_balance_sheet
ingest_balance = ingest_balance_sheet


def ingest_aging(store: SnapshotStore, tenant_id: str, rows: list[dict],
                 source_system: str = "manual") -> None:
    prepared = _normalise_report_cells(tenant_id, rows, source_system, "Aging")
    ingest_report_cells(store, tenant_id, prepared)


ingest_ar_aging = ingest_aging
ingest_ap_aging = ingest_aging


def _normalise_report_cells(tenant_id: str, rows: list[dict], source_system: str, report_name: str) -> list[dict]:
    prepared = []
    for i, r in enumerate(rows):
        prepared.append({
            "tenant_id": tenant_id,
            "source_system": r.get("source_system", source_system),
            "report_name": r.get("report_name", report_name),
            "report_key": r.get("report_key", report_name),
            "start_date": r.get("start_date"),
            "end_date": r.get("end_date"),
            "basis": r.get("basis"),
            "currency": normalize_currency(r.get("currency", "USD")) or "USD",
            "row_index": r.get("row_index", i),
            "row_kind": r.get("row_kind", "data"),
            "row_group": r.get("row_group"),
            "row_path": r.get("row_path"),
            "row_label": r.get("row_label", r.get("label", "")),
            "row_ref": r.get("row_ref"),
            "column_index": r.get("column_index", 0),
            "column_key": r.get("column_key"),
            "column_title": r.get("column_title"),
            "column_start": r.get("column_start"),
            "column_end": r.get("column_end"),
            "value_text": r.get("value_text"),
            "value_amount": r.get("value_amount", r.get("amount", 0)),
            "source_ref": r.get("source_ref", f"ingest:{report_name}:{i}"),
        })
    return prepared
"""Reporting datasets registered in yoraito_core.ledger.DATASETS."""

from __future__ import annotations

import pyarrow as pa
from yoraito_core.ledger import AMOUNT, DATASETS, RATE, TIMESTAMP

_S = pa.string()

KPI_DEFINITIONS = pa.schema([
    pa.field("tenant_id", _S, nullable=False),
    pa.field("kpi_id", _S, nullable=False),
    pa.field("code", _S, nullable=False),
    pa.field("name", _S, nullable=False),
    pa.field("formula", _S, nullable=False),
    pa.field("category", _S, nullable=False),
    pa.field("unit", _S),
    pa.field("target", AMOUNT),
    pa.field("threshold_green", AMOUNT),
    pa.field("threshold_red", AMOUNT),
    pa.field("source_ref", _S, nullable=False),
    pa.field("created_at", TIMESTAMP),
])

SAVED_REPORTS = pa.schema([
    pa.field("tenant_id", _S, nullable=False),
    pa.field("report_id", _S, nullable=False),
    pa.field("kind", _S, nullable=False),
    pa.field("entity_id", _S),
    pa.field("period", _S, nullable=False),
    pa.field("title", _S, nullable=False),
    pa.field("status", _S, nullable=False),
    pa.field("file_path", _S),
    pa.field("file_hash", _S),
    pa.field("source_ref", _S, nullable=False),
    pa.field("created_at", TIMESTAMP),
])

REPORT_PACKS = pa.schema([
    pa.field("tenant_id", _S, nullable=False),
    pa.field("pack_id", _S, nullable=False),
    pa.field("entity_id", _S),
    pa.field("period", _S, nullable=False),
    pa.field("title", _S, nullable=False),
    pa.field("sections", _S),  # JSON text
    pa.field("file_path", _S),
    pa.field("file_hash", _S),
    pa.field("source_ref", _S, nullable=False),
    pa.field("created_at", TIMESTAMP),
])

REPORT_LINEAGE = pa.schema([
    pa.field("tenant_id", _S, nullable=False),
    pa.field("lineage_id", _S, nullable=False),
    pa.field("kpi_id", _S, nullable=False),
    pa.field("period", _S, nullable=False),
    pa.field("source_type", _S, nullable=False),
    pa.field("source_id", _S, nullable=False),
    pa.field("source_field", _S),
    pa.field("source_system", _S),
    pa.field("source_timestamp", TIMESTAMP),
    pa.field("source_ref", _S, nullable=False),
])

VARIANCES = pa.schema([
    pa.field("tenant_id", _S, nullable=False),
    pa.field("variance_id", _S, nullable=False),
    pa.field("kpi_id", _S, nullable=False),
    pa.field("period", _S, nullable=False),
    pa.field("actual", AMOUNT, nullable=False),
    pa.field("budget", AMOUNT),
    pa.field("prior_year", AMOUNT),
    pa.field("forecast", AMOUNT),
    pa.field("prior_period", AMOUNT),
    pa.field("variance_budget", AMOUNT),
    pa.field("variance_budget_pct", RATE),
    pa.field("variance_prior_year", AMOUNT),
    pa.field("variance_prior_year_pct", RATE),
    pa.field("explanation", _S),
    pa.field("source_ref", _S, nullable=False),
    pa.field("created_at", TIMESTAMP),
])

MIS_MAPPINGS = pa.schema([
    pa.field("tenant_id", _S, nullable=False),
    pa.field("mapping_id", _S, nullable=False),
    pa.field("head_label", _S, nullable=False),
    pa.field("line_code", _S, nullable=False),
    pa.field("line_label", _S, nullable=False),
    pa.field("source_ref", _S, nullable=False),
    pa.field("created_at", TIMESTAMP),
])

REPORTING_DATASETS: dict[str, pa.Schema] = {
    "kpi_definitions": KPI_DEFINITIONS,
    "saved_reports": SAVED_REPORTS,
    "report_packs": REPORT_PACKS,
    "report_lineage": REPORT_LINEAGE,
    "mis_mappings": MIS_MAPPINGS,
    "variances": VARIANCES,
}


def register() -> None:
    for name, schema in REPORTING_DATASETS.items():
        existing = DATASETS.get(name)
        if existing is not None and not existing.equals(schema):
            raise RuntimeError(f"dataset {name!r} already exists in yoraito_core with a different schema")
        DATASETS[name] = schema


register()
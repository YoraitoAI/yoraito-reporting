"""Write the current reporting state to Parquet snapshots."""

from __future__ import annotations

from datetime import datetime, timezone

from yoraito_core.ledger import to_table
from yoraito_core.storage import SnapshotStore

from . import schemas  # noqa: F401
from .kpi import default_kpis, KPI_REGISTRY
from .paths import snapshot_root


from datetime import date as _date_type


def _ts(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value).astimezone(timezone.utc)
    except ValueError:
        return None


def _date(value) -> _date_type | None:
    if value is None or isinstance(value, _date_type):
        return value
    try:
        return _date_type.fromisoformat(str(value)[:10])
    except (ValueError, TypeError):
        return None


TENANT = "default"


def project(events: list[dict], tenant_id: str) -> dict[str, list[dict]]:
    rows: dict[str, list[dict]] = {
        "kpi_definitions": [],
        "saved_reports": [],
        "report_packs": [],
        "report_lineage": [],
        "mis_mappings": [],
    }
    # KPI definitions from registry (ensure defaults registered)
    default_kpis()
    for k in KPI_REGISTRY.values():
        rows["kpi_definitions"].append({
            "tenant_id": tenant_id,
            "kpi_id": k.code,
            "code": k.code,
            "name": k.name,
            "formula": k.formula,
            "category": k.category,
            "unit": k.unit,
            "target": k.target,
            "threshold_green": k.threshold_green,
            "threshold_red": k.threshold_red,
            "source_ref": f"kpi-registry:{k.code}",
        })
    # Saved reports reconstructed directly from events.
    for ev in events:
        if ev.get("type") == "report_created":
            p = ev.get("payload") or {}
            rows["saved_reports"].append({
                "tenant_id": tenant_id,
                "report_id": ev["report_id"],
                "kind": p.get("kind", "report"),
                "entity_id": p.get("entity_id"),
                "period": p.get("period", ""),
                "title": p.get("title", ""),
                "status": "draft",
                "file_path": None,
                "file_hash": None,
                "source_ref": f"event-log:{ev['report_id']}#{ev['seq']}",
                "created_at": _ts(ev.get("ts")),
            })
    return rows


def sync(store: SnapshotStore, tenant_id: str, events: list[dict]) -> dict[str, tuple[str, bool]]:
    result = {}
    for dataset, rows in project(events, tenant_id).items():
        table = to_table(dataset, rows)
        info, created = store.write(tenant_id, dataset, table)
        result[dataset] = (info.snapshot_id, created)
    return result
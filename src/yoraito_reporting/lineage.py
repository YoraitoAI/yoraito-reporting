"""Data lineage tracking: KPI -> account -> transaction -> source.

Records can be kept in-memory (LineageStore) or persisted to the Parquet
``report_lineage`` dataset via the helpers below, which is what makes
drill-down survive a restart.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from yoraito_core.storage import SnapshotStore

from .ingest import ingest_rows


@dataclass
class LineageRecord:
    kpi_id: str
    period: str
    source_type: str
    source_id: str
    source_field: str | None = None
    source_system: str | None = None
    source_timestamp: datetime | None = None
    lineage_id: str | None = None

    def to_row(self, tenant_id: str) -> dict[str, Any]:
        return {
            "tenant_id": tenant_id,
            "lineage_id": self.lineage_id or f"{self.kpi_id}:{self.period}:{self.source_id}",
            "kpi_id": self.kpi_id,
            "period": self.period,
            "source_type": self.source_type,
            "source_id": self.source_id,
            "source_field": self.source_field,
            "source_system": self.source_system,
            "source_timestamp": self.source_timestamp,
            "source_ref": f"lineage:{self.kpi_id}:{self.source_id}",
        }


def record_lineage(store: "LineageStore", rec: "LineageRecord") -> None:
    store.record(rec)


def add_lineage(store: "LineageStore", rec: "LineageRecord") -> None:
    store.record(rec)


def get_lineage(store, tenant_id, kpi_id, period=None):
    return LineageStore.drill_down(store, tenant_id, kpi_id, period)


def drill_down_chain(store, tenant_id, kpi_id, period=None):
    """Return lineage records grouped by level for full drill-down."""
    rows = LineageStore.drill_down(store, tenant_id, kpi_id, period)
    chain = {"kpi": kpi_id, "period": period, "levels": {}}
    for r in rows:
        st = r.get("source_type", "unknown")
        chain["levels"].setdefault(st, []).append(r)
    return chain


def drill_down(store, tenant_id, kpi_id, period=None):
    return LineageStore.drill_down(store, tenant_id, kpi_id, period)


class LineageStore:
    def __init__(self) -> None:
        self._records: list[LineageRecord] = []

    def record(self, rec: LineageRecord) -> None:
        self._records.append(rec)

    def for_kpi(self, kpi_id: str, period: str | None = None) -> list[LineageRecord]:
        out = [r for r in self._records if r.kpi_id == kpi_id]
        if period is not None:
            out = [r for r in out if r.period == period]
        return out

    def all(self) -> list[LineageRecord]:
        return list(self._records)

    def persist(self, store: SnapshotStore, tenant_id: str) -> None:
        rows = [r.to_row(tenant_id) for r in self._records]
        ingest_rows(store, tenant_id, "report_lineage", rows)

    @staticmethod
    def drill_down(store: SnapshotStore, tenant_id: str, kpi_id: str,
                   period: str | None = None) -> list[dict]:
        """Return persisted lineage rows for a KPI (drill-down)."""
        sql = f"SELECT * FROM report_lineage WHERE kpi_id = '{kpi_id}'"
        if period is not None:
            sql += f" AND period = '{period}'"
        try:
            return store.sql(tenant_id, sql).to_pylist()
        except Exception:
            # fall back to direct read
            infos, table = store.read_current(tenant_id, "report_lineage")
            rows = table.to_pylist()
            out = [r for r in rows if r["kpi_id"] == kpi_id]
            if period is not None:
                out = [r for r in out if r["period"] == period]
            return out

    @staticmethod
    def ingest(store: SnapshotStore, tenant_id: str, records: list[LineageRecord]) -> None:
        rows = [r.to_row(tenant_id) for r in records]
        ingest_rows(store, tenant_id, "report_lineage", rows)
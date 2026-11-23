"""Data lineage tracking: KPI -> account -> transaction -> source."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class LineageRecord:
    kpi_id: str
    period: str
    source_type: str
    source_id: str
    source_field: str | None = None
    source_system: str | None = None
    source_timestamp: datetime | None = None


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
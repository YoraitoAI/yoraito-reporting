"""Sidecar JSON lineage: export lineage as sidecar JSON files."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .lineage import LineageStore
from yoraito_core.storage import SnapshotStore


def export_sidecar(store: SnapshotStore, tenant_id: str, kpi_id: str, period: str | None = None,
                   output_dir: str | Path = ".") -> Path:
    rows = LineageStore.drill_down(store, tenant_id, kpi_id, period)
    sidecar = {"kpi_id": kpi_id, "period": period, "lineage": rows,
               "exported_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat()}
    out = Path(output_dir) / f"{kpi_id}_{period or 'all'}.lineage.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(sidecar, indent=2, default=str))
    return out


def import_sidecar(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text())
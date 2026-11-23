"""FastAPI web application for yoraito-reporting."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from yoraito_reporting import __version__
from yoraito_reporting.kpi import default_kpis, KPI_REGISTRY, evaluate_formula
from yoraito_reporting.lineage import LineageStore
from yoraito_reporting.kpi_engine import compute_kpis

DEFAULT_PORT = 17922

app = FastAPI(title="yoraito-reporting", description="Financial reporting", version=__version__)

static_dir = Path(__file__).parent / "static"
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir), html=True), name="static")


@app.get("/", response_class=HTMLResponse)
def index():
    index_path = static_dir / "index.html"
    if index_path.exists():
        return HTMLResponse(content=index_path.read_text(encoding="utf-8"))
    return HTMLResponse(content="<h1>yoraito-reporting</h1>")


@app.get("/api/health")
def health():
    return {"status": "ok", "version": __version__}


@app.get("/api/kpis")
def list_kpis():
    ks = default_kpis()
    return JSONResponse(content=[k.to_dict() for k in ks])


@app.post("/api/kpis/evaluate")
def evaluate(body: dict):
    formula = body.get("formula")
    values = body.get("values", {})
    if not formula:
        raise HTTPException(status_code=422, detail="formula is required")
    try:
        result = evaluate_formula(formula, values)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return {"result": str(result)}


@app.get("/api/kpis/{code}")
def get_kpi(code: str):
    ks = {k.code: k for k in default_kpis()}
    if code not in ks:
        raise HTTPException(status_code=404, detail="kpi not found")
    k = ks[code]
    return JSONResponse(content=k.to_dict())


@app.get("/api/lineage/{kpi_id}")
def get_lineage(kpi_id: str, period: str | None = None, tenant_id: str = "default"):
    from yoraito_core.storage import SnapshotStore
    from yoraito_reporting.paths import snapshot_root
    store = SnapshotStore(snapshot_root())
    rows = LineageStore.drill_down(store, tenant_id, kpi_id, period)
    return JSONResponse(content=rows)


@app.get("/api/dashboard")
def dashboard(values: dict | None = None):
    from yoraito_reporting.dashboard import dashboard_data
    v = values or {}
    return JSONResponse(content=dashboard_data(v))
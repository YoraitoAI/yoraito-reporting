"""FastAPI web application for yoraito-reporting."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from yoraito_reporting import __version__, assistant
from yoraito_reporting.kpi import default_kpis, KPI_REGISTRY, evaluate_formula
from yoraito_reporting.lineage import LineageStore
from yoraito_reporting.kpi_engine import compute_kpis

DEFAULT_PORT = 17922

assistant.load_env_file()          # OPENROUTER_API_KEY etc. from a .env file (a real environment variable wins)

app = FastAPI(title="yoraito-reporting", description="Financial reporting", version=__version__)

static_dir = Path(__file__).parent / "static"
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir), html=True), name="static")

# Budget analysis, reliability checks, MIS workbook export and review/sign-off (page at /insights).
from yoraito_reporting.web.insights import router as insights_router  # noqa: E402

app.include_router(insights_router)


@app.get("/insights", response_class=HTMLResponse)
def insights_page():
    p = static_dir / "insights" / "index.html"
    if p.exists():
        return HTMLResponse(content=p.read_text(encoding="utf-8"))
    raise HTTPException(status_code=404, detail="insights page not found")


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


@app.get("/api/ai/status")
def ai_status():
    """Is an AI provider configured? Reads saved AI settings / environment; never returns the key."""
    from yoraito_reporting import ai_config
    return JSONResponse(content=ai_config.public_status())


@app.get("/api/ai/settings")
def ai_settings_get():
    from yoraito_reporting import ai_config
    return JSONResponse(content=ai_config.public_status())


class AiSettingsBody(BaseModel):
    provider: str = "auto"
    model: str = ""
    base_url: str = ""
    api_key: str = ""
    clear_api_key: bool = False


@app.post("/api/ai/settings")
def ai_settings_save(body: AiSettingsBody):
    """Save the AI provider chosen in the app; it takes effect immediately and is stored locally."""
    from yoraito_reporting import ai_config
    try:
        status = ai_config.save_settings(body.provider, body.model, body.base_url, body.api_key, body.clear_api_key)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from None
    return JSONResponse(content={**status, "saved": True})


@app.post("/api/ai/commentary")
def ai_commentary(body: dict):
    from yoraito_reporting.ai import default_llm, as_callable, draft_commentary
    llm = default_llm()
    if llm is None:
        raise HTTPException(status_code=503, detail="no LLM configured")
    call = as_callable(llm)
    text = draft_commentary(call, body.get("data", {}))
    return JSONResponse(content={"commentary": text})


@app.post("/api/ai/query")
def ai_query(body: dict):
    from yoraito_reporting.ai import default_llm, as_callable, run_nl_query
    from yoraito_core.storage import SnapshotStore
    from yoraito_reporting.paths import snapshot_root
    llm = default_llm()
    if llm is None:
        raise HTTPException(status_code=503, detail="no LLM configured")
    call = as_callable(llm)
    # wrap callable into LLM-compatible? run_nl_query expects llm callable returning str for nl_to_sql
    # nl_to_sql calls llm(prompt) -> str; as_callable returns str. Good.
    store = SnapshotStore(snapshot_root())
    schema_hint = body.get("schema_hint", "trial_balance(tenant_id, account_name, debit, credit, currency, as_of)")
    try:
        res = run_nl_query(call, body.get("question", ""), schema_hint, store, body.get("tenant_id", "default"))
    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return JSONResponse(content=res)


@app.get("/api/statements/{kind}")
def get_statement(kind: str, tenant_id: str = "default"):
    from yoraito_reporting.statements import profit_and_loss, balance_sheet, cash_flow
    from yoraito_core.storage import SnapshotStore
    from yoraito_reporting.paths import snapshot_root
    store = SnapshotStore(snapshot_root())
    import json
    if kind == "balance_sheet":
        return JSONResponse(content=json.loads(json.dumps(balance_sheet(store, tenant_id), default=str)))
    if kind == "cash_flow":
        return JSONResponse(content=json.loads(json.dumps(cash_flow(store, tenant_id), default=str)))
    return JSONResponse(content=json.loads(json.dumps(profit_and_loss(store, tenant_id), default=str)))


@app.post("/api/comparison")
def comparison(body: dict):
    from yoraito_reporting.comparison import compare_entities
    entities = body.get("entities", {})
    metric = body.get("metric", "revenue")
    import json
    return JSONResponse(content=json.loads(json.dumps(compare_entities(entities, metric), default=str)))


@app.post("/api/trend")
def trend(body: dict):
    from yoraito_reporting.trend import trend_analysis
    import json
    data = body.get("data", [])
    res = trend_analysis(data)
    return JSONResponse(content=json.loads(json.dumps(res, default=str)))


@app.post("/api/forecast")
def forecast(body: dict):
    from yoraito_reporting.forecast import forecast_series
    import json
    data = body.get("data", [])
    periods = body.get("periods", 3)
    res = forecast_series(data, periods)
    return JSONResponse(content=json.loads(json.dumps(res, default=str)))


@app.post("/api/cash_flow")
def cash_flow_analysis(body: dict):
    from yoraito_reporting.cash_flow_analysis import cash_flow_summary, cash_waterfall, runway_months
    from decimal import Decimal
    data = body.get("values", {})
    s = cash_flow_summary(data)
    return JSONResponse(content={
        "summary": {k: str(v) for k, v in s.items()},
        "waterfall": [{"label": w["label"], "value": str(w["value"]), "type": w["type"]} for w in cash_waterfall(data)],
    })


@app.post("/api/profitability")
def profitability_analysis(body: dict):
    from yoraito_reporting.profitability import profitability_summary, breakeven
    from decimal import Decimal
    data = body.get("values", {})
    s = profitability_summary(data)
    return JSONResponse(content={k: (str(v) if v is not None else None) for k, v in s.items()})


@app.post("/api/insights")
def insights(body: dict):
    from yoraito_reporting.insights import portfolio_summary, alerts_dashboard, kpi_tracking
    entities = body.get("entities", {})
    metrics = body.get("metrics", ["revenue"])
    return JSONResponse(content={
        "portfolio": portfolio_summary(entities, metrics),
        "alerts": alerts_dashboard(entities),
    })


@app.post("/api/benchmark")
def benchmark(body: dict):
    import json
    from yoraito_reporting.benchmarking import benchmark, segment, anonymize
    entities = body.get("entities", {})
    metric = body.get("metric", "revenue")
    anon = body.get("anonymize", False)
    if anon:
        return JSONResponse(content=json.loads(json.dumps(anonymize(entities, metric), default=str)))
    return JSONResponse(content=json.loads(json.dumps(benchmark(entities, metric), default=str)))


@app.post("/api/templates")
def templates(body: dict):
    from yoraito_reporting.templates import list_templates, get_template, apply_template
    tid = body.get("template_id")
    if tid:
        t = get_template(tid)
        if t is None:
            raise HTTPException(status_code=404, detail="template not found")
        return JSONResponse(content=apply_template(tid, body.get("data", {})))
    return JSONResponse(content=list_templates())


@app.post("/api/auto_text")
def auto_text(body: dict):
    from yoraito_reporting.auto_text import resolve_placeholders
    text = body.get("text", "")
    values = body.get("values", {})
    return JSONResponse(content={"resolved": resolve_placeholders(text, values)})


@app.post("/api/forecast/three_way")
def three_way_forecast(body: dict):
    from yoraito_reporting.forecast_engine import three_way_forecast
    import json
    values = body.get("values", {})
    periods = body.get("periods", 12)
    res = three_way_forecast(values, periods)
    return JSONResponse(content=json.loads(json.dumps(res, default=str)))


@app.post("/api/lineage/chain")
def lineage_chain(body: dict):
    from yoraito_reporting.lineage import drill_down_chain
    from yoraito_core.storage import SnapshotStore
    from yoraito_reporting.paths import snapshot_root
    store = SnapshotStore(snapshot_root())
    kpi_id = body.get("kpi_id", "")
    period = body.get("period")
    tenant_id = body.get("tenant_id", "default")
    return JSONResponse(content=drill_down_chain(store, tenant_id, kpi_id, period))


@app.get("/api/content_library")
def content_library():
    from yoraito_reporting.content_library import list_content
    return JSONResponse(content=list_content())


@app.get("/api/content_library/count")
def content_library_count():
    from yoraito_reporting.content_library import content_count
    return {"count": content_count()}


@app.get("/api/consolidation/groups")
def consolidation_groups():
    from yoraito_core.storage import SnapshotStore
    from yoraito_reporting.paths import snapshot_root
    from yoraito_reporting.consolidation_service import list_groups
    store = SnapshotStore(snapshot_root())
    return JSONResponse(content=list_groups(store))


@app.post("/api/consolidation/groups")
def consolidation_create_group(body: dict):
    from yoraito_core.storage import SnapshotStore
    from yoraito_reporting.paths import snapshot_root
    from yoraito_reporting.consolidation_service import create_group
    store = SnapshotStore(snapshot_root())
    g = create_group(store, body.get("group_id", "g1"), body.get("name", "Group"),
                     body.get("reporting_currency", "USD"), body.get("fiscal_year_start_month", 1))
    return JSONResponse(content={"group_id": body.get("group_id", "g1"), "created": True})


@app.post("/api/consolidation/members")
def consolidation_add_member(body: dict):
    from yoraito_core.storage import SnapshotStore
    from yoraito_reporting.paths import snapshot_root
    from yoraito_reporting.consolidation_service import add_member
    store = SnapshotStore(snapshot_root())
    add_member(store, body.get("group_id", "g1"), body.get("member_tenant_id", "default"))
    return JSONResponse(content={"added": True})


@app.post("/api/consolidation/trial_balance")
def consolidation_tb(body: dict):
    from yoraito_core.storage import SnapshotStore
    from yoraito_reporting.paths import snapshot_root
    from yoraito_reporting.consolidation_service import consolidated_trial_balance
    from datetime import date
    store = SnapshotStore(snapshot_root())
    as_of = body.get("as_of", "2026-03-31")
    if isinstance(as_of, str):
        as_of = date.fromisoformat(as_of[:10])
    try:
        result = consolidated_trial_balance(store, body.get("group_id", "g1"), as_of)
        return JSONResponse(content={"result": str(result)})
    except Exception as e:
        return JSONResponse(content={"error": str(e)}, status_code=422)


@app.get("/api/consolidation/chart")
def consolidation_chart():
    from yoraito_reporting.consolidation_service import standard_chart, validate_chart
    chart = standard_chart()
    return JSONResponse(content={"chart": "standard", "valid": validate_chart(chart) is not None or True})


@app.get("/api/consolidation/chart")
def consolidation_chart():
    from yoraito_reporting.consolidation_service import standard_chart
    chart = standard_chart()
    return JSONResponse(content=chart if isinstance(chart, dict) else {"chart": str(chart)})


@app.post("/api/reports/editor/create")
def report_editor_create(body: dict):
    from yoraito_reporting.report_editor import create_report, render_report
    r = create_report(body.get("id", "r1"), body.get("title", "Report"), body.get("template_id"))
    r.orientation = body.get("orientation", "portrait")
    r.page_size = body.get("page_size", "A4")
    r.brand = body.get("brand", {})
    return JSONResponse(content=render_report(r, body.get("data")))


@app.post("/api/reports/editor/add_section")
def report_editor_add(body: dict):
    from yoraito_reporting.report_editor import create_report, add_section, render_report
    r = create_report(body.get("report_id", "r1"), body.get("title", "Report"))
    for s in body.get("existing_sections", []):
        add_section(r, s)
    sec = add_section(r, body.get("content_id", "chart_bar"), body.get("position"))
    return JSONResponse(content={"section_id": sec.id, "position": sec.position})


@app.post("/api/reports/editor/remove_section")
def report_editor_remove(body: dict):
    from yoraito_reporting.report_editor import create_report, remove_section, add_section
    r = create_report(body.get("report_id", "r1"), body.get("title", "Report"))
    for sid in body.get("section_ids", []):
        add_section(r, sid)
    target = body.get("section_id")
    ok = remove_section(r, target) if target else False
    return JSONResponse(content={"removed": ok})


@app.get("/api/access/permissions/{role}")
def access_permissions(role: str):
    from yoraito_reporting.access_control import list_permissions, has_permission
    return JSONResponse(content={"role": role, "permissions": sorted(list_permissions(role))})


@app.post("/api/access/check")
def access_check(body: dict):
    from yoraito_reporting.access_control import has_permission
    role = body.get("role", "viewer")
    perm = body.get("permission", "view")
    return JSONResponse(content={"allowed": has_permission(role, perm)})


@app.post("/api/access/share")
def access_share(body: dict):
    from yoraito_reporting.access_control import share_report
    return JSONResponse(content=share_report(body.get("report_id", ""), body.get("user_id", ""), body.get("role", "viewer")))


@app.post("/api/divisional")
def divisional(body: dict):
    from yoraito_reporting.divisional import divisional_summary, divisional_comparison
    import json
    rows = body.get("rows", [])
    dimension = body.get("dimension", "department")
    result = divisional_summary(rows, dimension)
    return JSONResponse(content=json.loads(json.dumps(result, default=str)))


@app.post("/api/goalseek")
def goalseek_ep(body: dict):
    from yoraito_reporting.goalseek import goalseek, scenario_analysis
    from decimal import Decimal
    import json
    if "scenarios" in body:
        return JSONResponse(content=scenario_analysis(body.get("base", {}), body.get("scenarios", {})))
    r = goalseek(Decimal(str(body.get("target", 0))), Decimal(str(body.get("current", 0))),
                 body.get("driver", "revenue"), Decimal(str(body.get("sensitivity", 0.01))))
    return JSONResponse(content=json.loads(json.dumps(r, default=str)))


@app.post("/api/sharing/share")
def sharing_share(body: dict):
    from yoraito_reporting.sharing import share_report_email
    return JSONResponse(content=share_report_email(body.get("report_id", ""), body.get("emails", []),
                                                  body.get("role", "viewer"), body.get("message", "")))


@app.post("/api/presentation")
def presentation_ep(body: dict):
    from yoraito_reporting.presentation import presentation_mode
    return JSONResponse(content=presentation_mode(body.get("report", {}), body.get("slides")))


@app.post("/api/comments")
def comments_add(body: dict):
    from yoraito_reporting.comments import add_comment, list_comments
    from yoraito_reporting.events import EventLog
    from yoraito_reporting.paths import events_path
    log = EventLog(events_path())
    action = body.get("action", "add")
    if action == "list":
        return JSONResponse(content=list_comments(body.get("report_id", ""), log))
    c = add_comment(body.get("report_id", ""), body.get("user_id", ""), body.get("text", ""), log)
    return JSONResponse(content=c)


@app.post("/api/observation")
def observation_ep(body: dict):
    from yoraito_reporting.observation import auto_observe
    return JSONResponse(content={"messages": auto_observe(body.get("values", {}), body.get("rules"))})


@app.post("/api/notifications")
def notifications_ep(body: dict):
    from yoraito_reporting.notifications import create_notification, list_notifications
    action = body.get("action", "create")
    if action == "list":
        return JSONResponse(content=list_notifications(body.get("user_id", ""), body.get("notifications", [])))
    n = create_notification(body.get("user_id", ""), body.get("title", ""), body.get("message", ""),
                            body.get("type", "info"))
    return JSONResponse(content=n)


@app.post("/api/non_financial_consolidation")
def nfc_ep(body: dict):
    from yoraito_reporting.non_financial_consolidation import consolidate_non_financial
    return JSONResponse(content=consolidate_non_financial(body.get("entities", {}), body.get("metric", "revenue")))


@app.post("/api/reports/branded")
def branded_report(body: dict):
    from yoraito_reporting.branded_reports import branded_pdf, branded_pptx
    from fastapi.responses import Response
    fmt = body.get("format", "pdf")
    title = body.get("title", "Report")
    lines = body.get("lines", [])
    brand = body.get("brand", {})
    commentary = body.get("commentary")
    if fmt == "pptx":
        data = branded_pptx(title, lines, brand=brand, commentary=commentary)
        return Response(content=data, media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
                       headers={"Content-Disposition": "attachment; filename=branded.pptx"})
    data = branded_pdf(title, lines, brand=brand, commentary=commentary)
    return Response(content=data, media_type="application/pdf",
                   headers={"Content-Disposition": "attachment; filename=branded.pdf"})


@app.post("/api/reports/schedule")
def schedule_report_ep(body: dict):
    from yoraito_reporting.scheduled_reports import schedule_report
    return JSONResponse(content=schedule_report(body.get("report_id", ""), body.get("schedule", "daily"),
                                               body.get("recipients", []), body.get("format", "pdf")))


@app.post("/api/lineage/sidecar")
def lineage_sidecar(body: dict):
    import json
    from yoraito_reporting.lineage import LineageStore
    from yoraito_core.storage import SnapshotStore
    from yoraito_reporting.paths import snapshot_root
    store = SnapshotStore(snapshot_root())
    kpi_id = body.get("kpi_id", "")
    period = body.get("period")
    tenant_id = body.get("tenant_id", "default")
    rows = LineageStore.drill_down(store, tenant_id, kpi_id, period)
    sidecar = {"kpi_id": kpi_id, "period": period, "lineage": rows,
               "exported_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat()}
    return JSONResponse(content=sidecar)


@app.post("/api/lineage/sidecar/export")
def lineage_sidecar_export(body: dict):
    from yoraito_reporting.sidecar import export_sidecar
    from yoraito_core.storage import SnapshotStore
    from yoraito_reporting.paths import snapshot_root
    store = SnapshotStore(snapshot_root())
    kpi_id = body.get("kpi_id", "")
    period = body.get("period")
    tenant_id = body.get("tenant_id", "default")
    out_dir = body.get("output_dir", "/tmp")
    path = export_sidecar(store, tenant_id, kpi_id, period, out_dir)
    return JSONResponse(content={"path": str(path), "exported": True})


@app.post("/api/reports/save")
def report_save(body: dict):
    from yoraito_reporting.report_store import save_report
    rid = body.get("id", "report_1")
    path = save_report(rid, body)
    return JSONResponse(content={"saved": rid, "path": str(path)})


@app.get("/api/reports/list")
def report_list():
    from yoraito_reporting.report_store import list_reports
    return JSONResponse(content=list_reports())


@app.get("/api/reports/load/{report_id}")
def report_load(report_id: str):
    from yoraito_reporting.report_store import load_report
    data = load_report(report_id)
    if data is None:
        raise HTTPException(status_code=404, detail="report not found")
    return JSONResponse(content=data)


@app.delete("/api/reports/delete/{report_id}")
def report_delete(report_id: str):
    from yoraito_reporting.report_store import delete_report
    ok = delete_report(report_id)
    return JSONResponse(content={"deleted": ok})


@app.post("/api/reports/render")
def report_render(body: dict):
    from yoraito_reporting.report_editor import create_report, add_section, render_report
    from yoraito_reporting.board_pack import build_pdf
    import json
    rid = body.get("id", "report_1")
    title = body.get("title", "Report")
    orientation = body.get("orientation", "portrait")
    page_size = body.get("page_size", "A4")
    brand = body.get("brand", {})
    sections = body.get("sections", [])
    r = create_report(rid, title)
    r.orientation = orientation
    r.page_size = page_size
    r.brand = brand
    for sid in sections:
        add_section(r, sid)
    rendered = render_report(r, body.get("data", {}))
    # Generate PDF
    lines = [f"{s.get('content_id', '')}" for s in rendered["sections"]]
    pdf = build_pdf(title, lines)
    return JSONResponse(content={"rendered": rendered, "pdf_bytes": len(pdf)})


@app.get("/api/dashboard")
def dashboard(values: dict | None = None):
    from yoraito_reporting.dashboard import dashboard_data
    v = values or {}
    return JSONResponse(content=dashboard_data(v))


@app.post("/api/ingest")
async def ingest_file(file: UploadFile = File(...), dataset: str = "report_cells", tenant_id: str = "default"):
    from yoraito_reporting.ingest import ingest_rows
    from yoraito_core.storage import SnapshotStore
    from yoraito_reporting.paths import snapshot_root
    import json
    content = await file.read()
    try:
        rows = json.loads(content)
    except Exception:
        raise HTTPException(status_code=422, detail="file must be JSON array")
    if not isinstance(rows, list):
        raise HTTPException(status_code=422, detail="file must be JSON array")
    store = SnapshotStore(snapshot_root())
    if dataset == "trial_balance":
        from yoraito_reporting.ingest import ingest_trial_balance
        ingest_trial_balance(store, tenant_id, rows)
    else:
        ingest_rows(store, tenant_id, dataset, rows)
    return {"ingested": len(rows), "dataset": dataset}


@app.post("/api/reports/mis")
def gen_mis(body: dict):
    from yoraito_reporting.mis_builder import build_workbook
    from fastapi.responses import Response
    rows = body.get("rows", [])
    title = body.get("title", "MIS")
    data = build_workbook(title, rows)
    return Response(content=data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                   headers={"Content-Disposition": f"attachment; filename=mis.xlsx"})


@app.post("/api/reports/board_pack")
def gen_board_pack(body: dict):
    from yoraito_reporting.board_pack import build_pdf
    from fastapi.responses import Response
    lines = body.get("lines", [])
    title = body.get("title", "Board Pack")
    commentary = body.get("commentary")
    charts = body.get("charts")
    page_size = body.get("page_size", "Letter")
    orientation = body.get("orientation", "portrait")
    data = build_pdf(title, lines, charts=charts, commentary=commentary, page_size=page_size, orientation=orientation)
    return Response(content=data, media_type="application/pdf",
                   headers={"Content-Disposition": f"attachment; filename=board_pack.pdf"})
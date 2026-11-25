"""HTTP API and page for budget analysis, reliability checks, MIS export and review/sign-off.

Kept in its own router (mounted by ``web/app.py``) so it carries no dependency on ``yoraito_core`` and can be tested alone.
Every number is computed by deterministic ``Decimal`` code; amounts leave this API as strings so no precision is lost.
"""

from __future__ import annotations

import json
import os
import re
from decimal import Decimal
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, Response

from yoraito_reporting import analysis, budget, checks, executive_summary, mis_report, revenue_fx
from yoraito_reporting.events import EventLog
from yoraito_reporting.review import ReviewError, ReviewStore, data_hash

router = APIRouter()
_static = Path(__file__).parent / "static"
_RID = re.compile(r"^[\w.:\-]{1,128}$")
_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
MAX_UPLOAD = 20 * 1024 * 1024


def _json(obj: Any) -> JSONResponse:
    return JSONResponse(content=json.loads(json.dumps(obj, default=str)))


def _bad(exc: Exception, code: int = 422) -> HTTPException:
    return HTTPException(status_code=code, detail=str(exc))


# -- demo data ---------------------------------------------------------------------------------------------------

_MONTHS = ["Jun-26", "Jul-26", "Aug-26"]


def _line(line, section, group, jun, jul, aug):
    return {"line": line, "section": section, "group": group,
            "months": {m: {"actual": a, "budget": b} for m, (a, b) in zip(_MONTHS, (jun, jul, aug))}}


def demo_data(broken: bool = False) -> dict:
    lines = [
        _line("Product sales", "income", "Revenue", (118000, 110000), (121000, 112000), (131000, 115000)),
        _line("Services revenue", "income", "Revenue", (42000, 45000), (40000, 45000), (39000, 45000)),
        _line("Other income", "income", "Other", (2000, 2000), (2500, 2000), (1800, 2000)),
        _line("Cost of goods sold", "expense", "Cost of sales", (61000, 58000), (63000, 59000), (68000, 60000)),
        _line("Salaries", "expense", "Employee cost", (52000, 52000), (52000, 52000), (53500, 52000)),
        _line("Contractors", "expense", "Employee cost", (6000, 8000), (5000, 8000), (4500, 8000)),
        _line("Marketing and ads", "expense", "Marketing", (9000, 8000), (11500, 8000), (14800, 8000)),
        _line("Events", "expense", "Marketing", (2000, 2500), (2000, 2500), (1500, 2500)),
        _line("Rent", "expense", "Premises", (7000, 7000), (7000, 7000), (7000, 7000)),
        _line("Utilities", "expense", "Premises", (1200, 1300), (1250, 1300), (1300, 1300)),
        _line("Software subscriptions", "expense", "Technology", (3100, 3000), (3200, 3000), (3300, 3000)),
        _line("Travel", "expense", "Admin", (2500, 3000), (3000, 3000), (9500, 3000)),
        _line("Professional fees", "expense", "Admin", (2200, 2500), (2400, 2500), (2300, 2500)),
        _line("Legal settlement", "expense", "Admin", (0, 0), (0, 0), (4200, 0)),
    ]
    debit = Decimal("158450.00")
    return {
        "title": "Management accounts", "client_name": "Demo Co", "currency": "USD", "symbol": "$", "style": "standard",
        "months": _MONTHS, "period_months": ["Aug-26"], "tolerance_pct": 5, "lines": lines,
        "tb": {"debit": str(debit), "credit": str(debit - Decimal("5000") if broken else debit)},
        "balance_sheet": {"assets": "412300.00", "liabilities": "158900.00", "equity": "253400.00"},
        "mapped": 40, "unmapped": 8, "unmapped_value": "2150.00",
        "fx_lines": [
            {"name": "Export - EU (EUR)", "budget_foreign": 40000, "actual_foreign": 44500, "budget_rate": "1.08", "actual_rate": "1.12"},
            {"name": "Export - UK (GBP)", "budget_foreign": 22000, "actual_foreign": 20500, "budget_rate": "1.26", "actual_rate": "1.24"},
        ],
    }


@router.get("/api/insights/demo")
def api_demo(broken: bool = False):
    """Sample report data. ``broken=true`` makes the trial balance unbalanced so the sign-off gate closes."""
    return _json(demo_data(broken))


# -- analysis ----------------------------------------------------------------------------------------------------

def run_analysis(data: dict) -> dict:
    """Everything derived from one report's data: budget vs actual, drivers, ratios, FX split, checks and the narrative."""
    lines = data.get("lines")
    if not isinstance(lines, list) or not lines:
        raise ValueError("'lines' must be a non-empty list of {line, section, actual, budget}")
    months = data.get("months") or []
    picked = data.get("period_months") or []
    if picked:
        bad = [m for m in picked if months and m not in months]
        if bad:
            raise ValueError(f"unknown period month(s): {', '.join(bad)}")
        use = budget.aggregate_periods(lines, picked)
    else:
        use = [{k: v for k, v in ln.items() if k != "months"} for ln in lines]
    tol = data.get("tolerance_pct", budget.DEFAULT_TOLERANCE_PCT)
    bva = budget.budget_vs_actual(use, tol, int(data.get("top_n", 5)))
    out: dict[str, Any] = {"bva": bva, "groups": analysis.drivers_by_group(use), "ratios": analysis.pct_of_revenue(use),
                           "period_months": picked or months}
    fx = None
    if data.get("fx_lines"):
        rate = data.get("default_budget_rate")
        fx = revenue_fx.fx_decomposition(data["fx_lines"], budget.to_decimal(rate) if rate not in (None, "") else None)
        out["fx"] = fx
    if data.get("months_elapsed"):
        n = int(data["months_elapsed"])
        out["run_rate"] = {"income": analysis.run_rate(bva["income"]["actual"], n), "expenses": analysis.run_rate(bva["expenses"]["actual"], n)}
    # month-on-month movement comes from the per-month figures the lines carry
    series = data.get("series") or {ln["line"]: [((ln.get("months") or {}).get(m) or {}).get("actual", 0) for m in months]
                                    for ln in lines if ln.get("months")}
    check_input = dict(data)
    check_input["lines"] = use
    if series and months:
        income_total = bva["income"]["actual"] or Decimal(0)
        check_input.update(series=series, months=months, spike_floor=data.get("spike_floor", income_total * Decimal("0.005")))
    out["mom"] = analysis.mom_deltas(series, months) if series and months else []
    out["checks"] = checks.run_battery(check_input)
    out["narrative"] = executive_summary.narrative(
        bva, picked or months, data.get("client_name", ""), data.get("symbol", ""), data.get("style", "standard"),
        fx["total"] if fx else None, data.get("cash"))
    return out


@router.post("/api/insights/analyze")
def api_analyze(body: dict):
    try:
        return _json(run_analysis(body))
    except (ValueError, KeyError, TypeError) as exc:
        raise _bad(exc) from None


@router.post("/api/insights/report/mis")
def api_mis(body: dict):
    try:
        res = run_analysis(body)
        xlsx = mis_report.build_mis_report(body.get("title", "Management accounts"), res["bva"],
                                           period=", ".join(res["period_months"]), currency=body.get("currency", ""),
                                           narrative_text=res["narrative"], ratios=res["ratios"], groups=res["groups"],
                                           fx=res.get("fx"), checks=res["checks"])
    except (ValueError, KeyError, TypeError) as exc:
        raise _bad(exc) from None
    return Response(content=xlsx, media_type=_XLSX, headers={"Content-Disposition": 'attachment; filename="mis-report.xlsx"'})


# -- budget files ------------------------------------------------------------------------------------------------

@router.post("/api/insights/budget/upload")
async def api_budget_upload(file: UploadFile = File(...), actual_names: str = Form("[]")):
    """Read a budget workbook and propose which of your lines each budget row belongs to (nothing is saved)."""
    raw = await file.read(MAX_UPLOAD + 1)
    if len(raw) > MAX_UPLOAD:
        raise HTTPException(status_code=413, detail=f"File too large (limit {MAX_UPLOAD // (1024 * 1024)} MB).")
    try:
        names = json.loads(actual_names)
        if not isinstance(names, list):
            raise ValueError
    except ValueError:
        raise HTTPException(status_code=422, detail="actual_names must be a JSON list of line names") from None
    try:
        rows = budget.parse_budget_workbook(raw)
    except Exception as exc:  # a corrupt or non-Excel upload
        raise HTTPException(status_code=422, detail=f"Could not read that file as an Excel workbook: {exc}") from None
    if not rows:
        raise HTTPException(status_code=422, detail="No budget table found: expected a row of month headings (like Apr-26) with a column of line names.")
    return _json({"rows": rows, "proposals": budget.propose_matches(rows, [str(n) for n in names]),
                  "months": sorted({m for r in rows for m in r["amounts"]})})


@router.post("/api/insights/budget/apply")
def api_budget_apply(body: dict):
    """Apply the matches a person confirmed: returns the lines with their ``budget`` filled in."""
    try:
        rows = [{"line": r["line"], "amounts": {m: budget.to_decimal(v) for m, v in r["amounts"].items()}} for r in body["rows"]]
        lines = budget.apply_budget(body["lines"], rows, body.get("confirmed") or {}, body.get("months"))
    except (ValueError, KeyError, TypeError) as exc:
        raise _bad(exc) from None
    return _json({"lines": lines})


# -- review and sign-off -----------------------------------------------------------------------------------------

def _review_store() -> ReviewStore:
    home = os.environ.get("YORAITO_REPORTING_HOME")
    if home:
        root = Path(home)
    else:
        try:
            from yoraito_reporting.paths import data_root
            root = data_root()
        except Exception:                      # yoraito_core not installed: fall back to a folder in the user's home
            root = Path.home() / ".yoraito" / "reporting"
    return ReviewStore(EventLog(root / "reviews.jsonl"))


def _rid(report_id: str) -> str:
    if not _RID.match(report_id):
        raise HTTPException(status_code=422, detail="report id may use letters, digits, . : _ - (max 128)")
    return report_id


def _fingerprint(data: dict | None) -> str | None:
    """What a decision is about: the numbers, not the presentation."""
    if not data:
        return None
    keys = ("lines", "tb", "trial_balance", "balance_sheet", "fx_lines", "mapped", "unmapped", "period_months", "tolerance_pct",
            "reported_profit", "tax", "reported_pat")
    return data_hash({k: data[k] for k in keys if k in data})


@router.get("/api/insights/review/{report_id}")
def api_review_get(report_id: str):
    return _json(_review_store().status(_rid(report_id)))


@router.post("/api/insights/review/{report_id}/status")
def api_review_status(report_id: str, body: dict):
    """Status, marked stale if ``data`` differs from what was approved."""
    return _json(_review_store().status(_rid(report_id), _fingerprint(body.get("data"))))


@router.post("/api/insights/review/{report_id}/comment")
def api_review_comment(report_id: str, body: dict):
    try:
        _review_store().comment(_rid(report_id), body.get("actor", ""), body.get("text", ""), body.get("line"))
    except ReviewError as exc:
        raise _bad(exc, 400) from None
    return _json(_review_store().status(_rid(report_id), _fingerprint(body.get("data"))))


@router.post("/api/insights/review/{report_id}/{action}")
def api_review_act(report_id: str, action: str, body: dict):
    data = body.get("data")
    try:
        battery = run_analysis(data)["checks"] if data else None        # the same checks the user saw on screen
        res = _review_store().act(_rid(report_id), action, body.get("actor", ""), body.get("comment", ""), _fingerprint(data), battery)
    except ReviewError as exc:
        raise _bad(exc, 400) from None
    except (ValueError, KeyError, TypeError) as exc:
        raise _bad(exc) from None
    return _json(res)


@router.get("/insights", response_class=HTMLResponse)
def insights_page():
    page = _static / "insights.html"
    if not page.exists():
        return HTMLResponse("<h1>insights page not found</h1>", status_code=404)
    return HTMLResponse(page.read_text(encoding="utf-8"))

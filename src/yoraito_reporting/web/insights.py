"""HTTP API and single-page app for budget analysis, reliability checks, MIS export, review/sign-off and user management.

Mounted by ``web/app.py`` (page at ``/insights``) and kept in its own router so it has no dependency on ``yoraito_core``.

Security model (modelled on reedai's login):

* every ``/api/insights`` and user-management endpoint needs a session, sent as an ``HttpOnly`` ``SameSite=Lax`` cookie that
  holds only a random token (the role is looked up server-side on each request, so changes and revocation take effect at once);
* role-based permissions (see ``auth.py``): viewers read, preparers edit data and submit, approvers decide, admins manage users;
* state-changing requests are refused when a browser ``Origin`` header names a different host (cross-site request forgery);
* repeated failed sign-ins lock that user/client pair out for five minutes;
* the person acting on a review is always the signed-in user, never a typed name.

Every number is computed by deterministic ``Decimal`` code; amounts leave this API as strings so no precision is lost.
"""

from __future__ import annotations

import copy
import json
import os
import re
import threading
from decimal import Decimal
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, Response

from yoraito_reporting import adjustments, analysis, auth, budget, cashflow, checks, executive_summary, health, mis_pack, mis_report, revenue_fx, tally_tb, tb_mapping, trial_balance
from yoraito_reporting.datasets import DatasetError, DatasetStore
from yoraito_reporting.events import EventLog
from yoraito_reporting.review import ReviewError, ReviewStore, data_hash

router = APIRouter()
_static = Path(__file__).parent / "static" / "insights"
_RID = re.compile(r"^[\w.:\-]{1,128}$")
_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
COOKIE = "yoraito_session"
MAX_UPLOAD = 20 * 1024 * 1024
_SAFE = ("GET", "HEAD", "OPTIONS")


# -- plumbing -----------------------------------------------------------------------------------------------------

def data_folder() -> Path:
    """Where accounts, datasets and the review log live (``YORAITO_REPORTING_HOME`` or the app's data folder)."""
    env = os.environ.get("YORAITO_REPORTING_HOME")
    if env:
        root = Path(env)
    else:
        try:
            from yoraito_reporting.paths import data_root
            root = data_root()
        except Exception:                      # yoraito_core not installed: fall back to a folder in the user's home
            root = Path.home() / ".yoraito" / "reporting"
    root.mkdir(parents=True, exist_ok=True)
    return root


def _auth() -> auth.Auth:
    return auth.get_auth(data_folder())


_singletons: dict[tuple, Any] = {}
_singletons_lock = threading.Lock()


def _shared(kind: str, factory):
    """One store object per kind and data folder for the whole process. Their locks only protect anything if every request uses
    the SAME object: a new store per request would give each request its own lock and let two writers collide."""
    key = (kind, str(data_folder().resolve()))
    with _singletons_lock:
        if key not in _singletons:
            _singletons[key] = factory()
        return _singletons[key]


def _datasets() -> DatasetStore:
    return _shared("datasets", lambda: DatasetStore(data_folder()))


def _mapping_store() -> tb_mapping.MappingStore:
    return _shared("mapping", lambda: tb_mapping.MappingStore(data_folder()))


def _review_store() -> ReviewStore:
    return _shared("review", lambda: ReviewStore(EventLog(data_folder() / "reviews.jsonl")))


def _check_unchanged(rec: dict, expected: str | None) -> None:
    """Optimistic concurrency: refuse to write over a dataset that changed since this person opened it."""
    if expected and rec.get("updated_at") != expected:
        raise HTTPException(status_code=409, detail="This dataset was changed by someone else since you opened it. Reload the page and try again.")


def _json(obj: Any, status: int = 200) -> JSONResponse:
    return JSONResponse(content=json.loads(json.dumps(obj, default=str)), status_code=status)


def _bad(exc: Exception, code: int = 422) -> HTTPException:
    return HTTPException(status_code=code, detail=str(exc))


def _check_origin(request: Request) -> None:
    """Refuse a state-changing request that a page on another site made with the user's cookie."""
    origin = request.headers.get("origin")
    if origin and urlparse(origin).netloc != request.headers.get("host"):
        raise HTTPException(status_code=403, detail="Cross-site request refused.")


def require(permission: str = "view"):
    def dependency(request: Request) -> dict:
        try:
            user = _auth().sessions.resolve(request.cookies.get(COOKIE))
        except auth.AuthError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from None
        if not user:
            raise HTTPException(status_code=401, detail="Sign in to continue.")
        if request.method not in _SAFE:
            _check_origin(request)
        if not auth.can(user["role"], permission):
            raise HTTPException(status_code=403, detail=f"Your role ({user['role']}) is not allowed to do this.")
        return user
    return dependency


def _set_session(resp: Response, request: Request, token: str) -> None:
    resp.set_cookie(COOKIE, token, max_age=auth.SESSION_TTL, httponly=True, samesite="lax", secure=request.url.scheme == "https", path="/")


def _me(user: dict | None, configured: bool) -> dict:
    return {"configured": configured, "authenticated": bool(user),
            "user": {"username": user["username"], "role": user["role"], "permissions": auth.permissions_for(user["role"])} if user else None}


# -- sample data --------------------------------------------------------------------------------------------------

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


# -- sign-in ------------------------------------------------------------------------------------------------------

@router.get("/api/auth/me")
def api_me(request: Request):
    """Who is signed in, and whether any account exists at all (the login page needs both)."""
    a = _auth()
    try:
        return _json(_me(a.sessions.resolve(request.cookies.get(COOKIE)), a.users.configured()))
    except auth.AuthError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from None


@router.post("/api/auth/setup")
def api_setup(request: Request, body: dict):
    """Create the first admin account. Only from this computer, and only while no account exists.

    The login page deliberately has no "first visitor becomes admin" rule for a shared or exposed server. The desktop
    app and a normal local install are different: there is exactly one person at the keyboard and no other way to create
    the first account. The route is still refused once any account exists.
    """
    _check_origin(request)
    host = request.client.host if request.client else ""
    if host not in ("127.0.0.1", "::1", "localhost", "testclient"):
        raise HTTPException(status_code=403, detail="The first account can only be created from this computer.")
    a = _auth()
    try:
        if a.users.configured():
            raise HTTPException(status_code=409, detail="An account already exists. Sign in instead.")
        user = a.users.create(str(body.get("username", "admin")).strip() or "admin",
                              str(body.get("password", "")), "admin")
    except auth.AuthError as exc:
        raise _bad(exc, 422) from None
    resp = _json(_me(user, True))
    _set_session(resp, request, a.sessions.create(user["username"]))
    return resp


@router.post("/api/auth/login")
def api_login(request: Request, body: dict):
    _check_origin(request)
    a = _auth()
    username = str(body.get("username", "")).strip()
    password = str(body.get("password", ""))
    try:
        configured = a.users.configured()
    except auth.AuthError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from None
    if not configured:
        raise HTTPException(status_code=503, detail="No account is set up yet. Start the server with YORAITO_ADMIN_PASSWORD set, "
                                                    "or run: python -m yoraito_reporting.auth create-user NAME --role admin")
    key, ukey = f"{request.client.host if request.client else '?'}|{username.lower()}", username.lower()
    wait = a.throttle.try_acquire(key) or a.user_throttle.try_acquire(ukey)     # count the attempt BEFORE the slow password check, atomically:
    if wait:                                                                    # parallel guesses cannot all slip past a lockout updated afterwards
        raise HTTPException(status_code=429, detail=f"Too many failed attempts. Try again in {wait} seconds.", headers={"Retry-After": str(wait)})
    user = a.users.authenticate(username, password)
    if not user:
        raise HTTPException(status_code=401, detail="Wrong username or password.")     # the same message whichever was wrong
    a.throttle.clear(key)
    a.user_throttle.clear(ukey)
    resp = _json(_me(user, True))                         # the cookie must be set on the response we actually return
    _set_session(resp, request, a.sessions.create(user["username"]))
    return resp


@router.post("/api/auth/logout")
def api_logout(request: Request):
    _check_origin(request)
    _auth().sessions.revoke(request.cookies.get(COOKIE))
    resp = _json({"ok": True})
    resp.delete_cookie(COOKIE, path="/")
    return resp


@router.post("/api/auth/password")
def api_change_password(request: Request, body: dict, user: dict = Depends(require("view"))):
    a = _auth()
    if not a.users.authenticate(user["username"], str(body.get("current", ""))):
        raise HTTPException(status_code=400, detail="Your current password is not right.")
    try:
        a.users.update(user["username"], password=str(body.get("new", "")))
    except auth.AuthError as exc:
        raise _bad(exc, 400) from None
    a.sessions.revoke_user(user["username"])                       # every other device is signed out; this one gets a fresh session
    resp = _json({"ok": True})
    _set_session(resp, request, a.sessions.create(user["username"]))
    return resp


@router.get("/api/auth/users")
def api_users(user: dict = Depends(require("users"))):
    return _json({"users": _auth().users.list(), "roles": auth.ROLES})


@router.post("/api/auth/users")
def api_create_user(body: dict, user: dict = Depends(require("users"))):
    try:
        return _json(_auth().users.create(body.get("username", ""), str(body.get("password", "")), body.get("role", "viewer")), 201)
    except auth.AuthError as exc:
        raise _bad(exc, 400) from None


@router.patch("/api/auth/users/{username}")
def api_update_user(username: str, body: dict, user: dict = Depends(require("users"))):
    a = _auth()
    if username.lower() == user["username"].lower() and (body.get("disabled") or body.get("role", "admin") != "admin"):
        raise HTTPException(status_code=400, detail="You cannot disable or demote your own account.")
    try:
        res = a.users.update(username, role=body.get("role"), disabled=body.get("disabled"), password=body.get("password"))
    except auth.AuthError as exc:
        raise _bad(exc, 400) from None
    if body.get("role") or body.get("disabled") or body.get("password"):
        a.sessions.revoke_user(username)
    return _json(res)


@router.delete("/api/auth/users/{username}")
def api_delete_user(username: str, user: dict = Depends(require("users"))):
    if username.lower() == user["username"].lower():
        raise HTTPException(status_code=400, detail="You cannot delete your own account.")
    try:
        _auth().users.delete(username)
    except auth.AuthError as exc:
        raise _bad(exc, 400) from None
    _auth().sessions.revoke_user(username)
    return {"ok": True}


# -- analysis -----------------------------------------------------------------------------------------------------

def run_analysis(data: dict) -> dict:
    """Everything derived from one report's data: budget vs actual, drivers, ratios, FX split, checks and the narrative."""
    lines = data.get("lines")
    if not isinstance(lines, list) or not lines:
        raise ValueError("'lines' must be a non-empty list of {line, section, actual, budget}")
    months = data.get("months") or []
    picked = data.get("period_months") or []
    if picked and not any(ln.get("months") for ln in lines):
        picked = []                                           # a flat dataset has no months: a leftover period choice must not zero everything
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
    tb_entry = (data.get("tb_periods") or {}).get((picked or months or [""])[-1])        # checks use the trial balance of the period on screen
    if tb_entry:
        check_input.update({k: tb_entry[k] for k in ("tb", "balance_sheet", "mapped", "unmapped", "unmapped_value") if k in tb_entry})
    if series and months:
        income_total = bva["income"]["actual"] or Decimal(0)
        check_input.update(series=series, months=months, spike_floor=data.get("spike_floor", income_total * Decimal("0.005")))
    out["mom"] = analysis.mom_deltas(series, months) if series and months else []
    out["trend"] = analysis.monthly_trend(lines, months) if months else []
    out["line_months"] = analysis.line_months(lines, months) if months else {}
    cur_key, tbp = (picked or months or [""])[-1], data.get("tb_periods") or {}
    cur = tbp.get(cur_key)
    if cur and cur.get("bs_lines"):                           # balance sheet and indirect cash flow, from the trial balances of this and the previous month
        earlier = [k for k in tbp if trial_balance.month_key(k) < trial_balance.month_key(cur_key)]
        prev = tbp.get(max(earlier, key=trial_balance.month_key)) if earlier else None
        out["balance_sheet"] = {"period": cur_key, "lines": cur["bs_lines"], "totals": cur["balance_sheet"], "basis": cur.get("basis", "month"),
                                "previous_period": max(earlier, key=trial_balance.month_key) if earlier else None, "previous_lines": prev["bs_lines"] if prev and prev.get("bs_lines") else None}
        if prev and prev.get("bs_lines"):
            out["cash_flow"] = {"period": cur_key, "previous_period": out["balance_sheet"]["previous_period"],
                                **cashflow.indirect_cash_flow(prev["bs_lines"], cur["bs_lines"], cur.get("period_profit", 0), cur.get("depreciation", 0),
                                                              _tb_profit(prev), _tb_profit(cur))}
    out["scorecard"] = health.scorecard(data, (picked or months or [""])[-1] if months else None)
    out["checks"] = checks.run_battery(check_input)
    out["narrative"] = executive_summary.narrative(
        bva, picked or months, data.get("client_name", ""), data.get("symbol", ""), data.get("style", "standard"),
        fx["total"] if fx else None, data.get("cash"))
    return out


_tb_profit = cashflow.tb_profit


@router.get("/api/insights/demo")
def api_demo(broken: bool = False, user: dict = Depends(require("view"))):
    """Sample report data. ``broken=true`` makes the trial balance unbalanced so the sign-off gate closes."""
    return _json(demo_data(broken))


@router.post("/api/insights/analyze")
def api_analyze(body: dict, user: dict = Depends(require("view"))):
    try:
        return _json(run_analysis(body))
    except (ValueError, KeyError, TypeError) as exc:
        raise _bad(exc) from None


@router.post("/api/insights/report/mis")
def api_mis(body: dict, user: dict = Depends(require("view"))):
    try:
        res = run_analysis(body)
        xlsx = mis_report.build_mis_report(body.get("title", "Management accounts"), res["bva"],
                                           period=", ".join(res["period_months"]), currency=body.get("currency", ""),
                                           narrative_text=res["narrative"], ratios=res["ratios"], groups=res["groups"],
                                           fx=res.get("fx"), checks=res["checks"])
    except (ValueError, KeyError, TypeError) as exc:
        raise _bad(exc) from None
    return Response(content=xlsx, media_type=_XLSX, headers={"Content-Disposition": 'attachment; filename="mis-report.xlsx"'})


@router.post("/api/insights/report/mis-pack")
def api_mis_pack(body: dict, user: dict = Depends(require("view"))):
    """The monthly MIS pack (Summary P&L, Summary BS with a check row, cash flow, metrics, budget, adjustments) for a saved dataset."""
    try:
        store = _datasets()
        dataset_id = body.get("dataset_id") or store.active_id()
        if not dataset_id:
            raise ValueError("There is no dataset to export.")
        rec = store.get(dataset_id)
        xlsx = mis_pack.build_pack(rec["data"])
    except DatasetError as exc:
        raise _bad(exc, 404) from None
    except (ValueError, KeyError, TypeError) as exc:
        raise _bad(exc) from None
    safe = re.sub(r"[^A-Za-z0-9._-]+", "-", rec["title"])[:60].strip("-") or "mis"
    return Response(content=xlsx, media_type=_XLSX, headers={"Content-Disposition": f'attachment; filename="{safe}-mis-pack.xlsx"'})


# -- saved datasets -----------------------------------------------------------------------------------------------

def _validated(data: Any) -> dict:
    if not isinstance(data, dict):
        raise HTTPException(status_code=422, detail="data must be an object")
    try:
        run_analysis(data)                               # refuse to save something the app cannot analyse
    except (ValueError, KeyError, TypeError) as exc:
        raise _bad(exc) from None
    return data


@router.get("/api/insights/workspace")
def api_workspace(user: dict = Depends(require("view"))):
    """What the app needs on opening: who you are, the saved datasets, and the active one (seeding the sample the first time)."""
    store = _datasets()
    active = store.ensure_seeded(demo_data)
    rec = store.get(active)
    return _json({"user": _me(user, True)["user"], "datasets": store.list(), "active_id": active, "title": rec["title"],
                  "demo": rec.get("demo", False), "updated_at": rec.get("updated_at"), "data": rec["data"]})


@router.get("/api/insights/datasets/{dataset_id}")
def api_dataset_get(dataset_id: str, user: dict = Depends(require("view"))):
    try:
        return _json(_datasets().get(dataset_id))
    except DatasetError as exc:
        raise _bad(exc, 404) from None


@router.post("/api/insights/datasets")
def api_dataset_create(body: dict, user: dict = Depends(require("edit"))):
    data = _validated(body.get("data"))
    title = str(body.get("title") or data.get("title") or "Untitled").strip()[:120]
    rec = _datasets().create(title, data)
    if body.get("activate", True):
        _datasets().activate(rec["id"])
    return _json({"id": rec["id"], "title": rec["title"]}, 201)


@router.put("/api/insights/datasets/{dataset_id}")
def api_dataset_save(dataset_id: str, body: dict, user: dict = Depends(require("edit"))):
    data = _validated(body.get("data"))
    store = _datasets()
    try:
        with store._lock:
            _check_unchanged(store.get(dataset_id), body.get("expected_updated_at"))
            rec = store.save(dataset_id, data, title=body.get("title"))
    except DatasetError as exc:
        raise _bad(exc, 404) from None
    return _json({"id": rec["id"], "title": rec["title"]})


@router.post("/api/insights/datasets/{dataset_id}/activate")
def api_dataset_activate(dataset_id: str, user: dict = Depends(require("edit"))):
    try:
        _datasets().activate(dataset_id)
    except DatasetError as exc:
        raise _bad(exc, 404) from None
    return {"ok": True}


@router.delete("/api/insights/datasets/{dataset_id}")
def api_dataset_delete(dataset_id: str, user: dict = Depends(require("edit"))):
    try:
        _datasets().delete(dataset_id)
    except DatasetError as exc:
        raise _bad(exc, 400) from None
    return {"ok": True}


# -- budget files -------------------------------------------------------------------------------------------------

@router.post("/api/insights/budget/upload")
async def api_budget_upload(file: UploadFile = File(...), actual_names: str = Form("[]"), user: dict = Depends(require("edit"))):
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
def api_budget_apply(body: dict, user: dict = Depends(require("edit"))):
    """Apply the matches a person confirmed: returns the lines with their ``budget`` filled in."""
    try:
        rows = [{"line": r["line"], "amounts": {m: budget.to_decimal(v) for m, v in r["amounts"].items()}} for r in body["rows"]]
        lines = budget.apply_budget(body["lines"], rows, body.get("confirmed") or {}, body.get("months"))
    except (ValueError, KeyError, TypeError) as exc:
        raise _bad(exc) from None
    return _json({"lines": lines})


# -- trial balance -> MIS -----------------------------------------------------------------------------------------

@router.get("/api/insights/tb/sample")
def api_tb_sample(period: str = "Aug-26", user: dict = Depends(require("view"))):
    """A balanced sample trial balance (also the template showing the layout) for one month, as CSV."""
    p = trial_balance.normalize_month(period) or "Aug-26"
    return Response(content=trial_balance.sample_trial_balance_csv(p), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="trial-balance-{p}.csv"'})


@router.post("/api/insights/tb/parse")
async def api_tb_parse(file: UploadFile = File(...), strip_rollups: str = Form("true"), sheet: str = Form(""), user: dict = Depends(require("edit"))):
    """Read a trial balance file and propose where each ledger goes in the MIS. Nothing is saved."""
    raw = await file.read(MAX_UPLOAD + 1)
    if len(raw) > MAX_UPLOAD:
        raise HTTPException(status_code=413, detail=f"File too large (limit {MAX_UPLOAD // (1024 * 1024)} MB).")
    if raw[:2] == b"PK" or (file.filename or "").lower().endswith(".xlsx"):             # a Tally-style file with several months side by side?
        try:
            multi = tally_tb.parse(raw, file.filename or "", sheet=sheet or None)
        except trial_balance.TrialBalanceError:
            multi = None
        if multi and multi["periods"]:
            return _json(_multi_parse_response(multi, file.filename or ""))
    try:
        grid = trial_balance.read_grid(raw, file.filename or "")
        res = trial_balance.parse_trial_balance(grid, strip_rollups=strip_rollups.lower() != "false")
    except trial_balance.TrialBalanceError as exc:
        raise _bad(exc) from None
    proposals = tb_mapping.propose(res["accounts"], _mapping_store().get())
    accounts = [{**p, "debit": a["debit"], "credit": a["credit"]} for a, p in zip(res["accounts"], proposals)]
    lay, guess = res["layout"], trial_balance.guess_period(file.filename or "", grid)
    hint = None
    try:                                                    # does this look like year to date rather than one month? (only a hint)
        store = _datasets()
        active = store.active_id()
        rec = store.get(active) if active else None
        if rec and rec["data"].get("tb_periods") and guess:
            stm = tb_mapping.build_statements(res["accounts"], {a["name"]: {"section": p["section"], "group": p["group"], "line": p["line"]} for a, p in zip(res["accounts"], proposals) if p["section"]})
            hint = tb_mapping.looks_cumulative(stm["pl"], rec["data"], guess)
    except (DatasetError, KeyError, ValueError):
        hint = None
    return _json({"filename": file.filename, "period_guess": guess, "totals": res["totals"], "warnings": res["warnings"], "skipped": res["skipped"], "removed_rollups": res["removed_rollups"],
                  "layout": {"header_row": lay["header_row"], "headers": lay["headers"], "mode": lay["mode"], "notes": lay["notes"]}, "cumulative_hint": hint,
                  "accounts": accounts, "sections": list(tb_mapping.SECTIONS)})


@router.post("/api/insights/tb/build")
def api_tb_build(body: dict, user: dict = Depends(require("edit"))):
    """Build the MIS from a trial balance and the mapping a person confirmed; saves it as a dataset (new, or one more period of the active one).

    ``basis`` says what the income and expense figures in the file cover: ``month`` (this month's movement) or ``ytd`` (the year so far:
    converted to this month using ``fy_start``, the number of the month the financial year starts in).
    """
    try:
        accounts = [{"name": str(a["name"]).strip(), "code": str(a.get("code", "")), "group": str(a.get("group", "")),
                     "debit": budget.to_decimal(a.get("debit"), "debit"), "credit": budget.to_decimal(a.get("credit"), "credit")} for a in body["accounts"]]
        if not accounts or any(not a["name"] for a in accounts):
            raise ValueError("accounts must be a non-empty list with a name on every row")
        mapping = body.get("mapping") or {}
        bad = sorted({str(m.get("section")) for m in mapping.values() if m.get("section") not in (None, "") and m.get("section") not in tb_mapping.SECTIONS})
        if bad:
            raise ValueError(f"unknown section(s): {', '.join(bad)}. Use one of: {', '.join(tb_mapping.SECTIONS)}")
        mapping = {n: m for n, m in mapping.items() if m.get("section")}
        period = trial_balance.normalize_month(body.get("period"))
        if not period:
            raise ValueError(f"{body.get('period')!r} is not a month: use something like Aug-26 or 2026-08.")
        basis, fy_start = body.get("basis", "month"), int(body.get("fy_start", 1))
        stm = tb_mapping.build_statements(accounts, mapping)
        if not stm["pl"]:
            raise ValueError("No income or expense ledger is mapped, so there is nothing to report. Place the ledgers first.")
        totals = {"debit": sum((a["debit"] for a in accounts), Decimal(0)), "credit": sum((a["credit"] for a in accounts), Decimal(0))}
        store = _datasets()
        title = str(body.get("title") or "Trial balance report").strip()[:100]
        if body.get("mode") == "add":
            with store._lock:                                # read, merge and write as one step
                active = store.ensure_seeded(demo_data)
                rec = store.get(active)
                if body.get("dataset_id") and body["dataset_id"] != active:
                    raise HTTPException(status_code=409, detail="The active dataset was changed since you opened this page. Reload and try again.")
                _check_unchanged(rec, body.get("expected_updated_at"))
                if not rec["data"].get("tb_periods"):
                    raise ValueError("The active dataset was not built from trial balances, so a period cannot be added to it. Build a new dataset instead.")
                data = _validated(tb_mapping.merge_period(rec["data"], period, stm, totals, basis=basis, fy_start=fy_start))
                store.save(active, data, title=rec["title"])
            ds_id, ds_title = active, rec["title"]
        else:
            data = _validated(tb_mapping.merge_period(None, period, stm, totals, title=title, basis=basis, fy_start=fy_start))
            rec = store.create(title, data)
            store.activate(rec["id"])
            ds_id, ds_title = rec["id"], rec["title"]
        remembered = _mapping_store().remember(mapping) if body.get("remember", True) else 0
    except HTTPException:
        raise
    except (ValueError, KeyError, TypeError, DatasetError) as exc:
        raise _bad(exc) from None
    entry = data["tb_periods"][period]
    return _json({"id": ds_id, "title": ds_title, "period": period, "remembered": remembered,
                  "summary": {"income": stm["income"], "expenses": stm["expenses"], "profit": stm["profit"], "period_profit": entry["period_profit"], "basis": basis,
                              "mapped": stm["mapped"], "unmapped": stm["unmapped"], "unmapped_accounts": stm["unmapped_accounts"], "balance_sheet": stm["balance_sheet"],
                              "balanced": abs(totals["debit"] - totals["credit"]) <= Decimal("0.5")}}, 201)


def _multi_parse_response(multi: dict, filename: str) -> dict:
    """The months of a multi-month file, each ledger once (placed from its group path), and how well each month balances."""
    latest_first = list(reversed(multi["periods"]))
    seen: dict[str, dict] = {}
    for p in latest_first:
        for a in p["accounts"]:
            seen.setdefault(a["name"], a)
    ledgers = list(seen.values())
    proposals = tb_mapping.propose(ledgers, _mapping_store().get())
    out_ledgers = [{**pr, "debit": a["debit"], "credit": a["credit"], "path": a["path"]} for a, pr in zip(ledgers, proposals)]
    periods = [{"period": p["period"], "debit": p["debit"], "credit": p["credit"], "difference": p["debit"] - p["credit"], "balanced": p["balanced"], "count": len(p["accounts"]),
                "accounts": [{"name": a["name"], "code": a["code"], "group": a["group"], "debit": a["debit"], "credit": a["credit"]} for a in p["accounts"]]} for p in multi["periods"]]
    return {"multi": True, "filename": filename, "sheet": multi["sheet"], "sheets": multi["sheets"], "warnings": multi["warnings"], "skipped": multi["skipped"], "layout": multi["layout"],
            "periods": periods, "accounts": out_ledgers, "sections": list(tb_mapping.SECTIONS), "period_guess": multi["periods"][-1]["period"]}


@router.post("/api/insights/tb/build-multi")
def api_tb_build_multi(body: dict, user: dict = Depends(require("edit"))):
    """Build several months from one multi-month file in a single step: all of them are saved, or none.

    ``periods`` is ``[{"period", "accounts": [{name, code, group, debit, credit}]}]``; ``mapping`` places every ledger once for all months;
    ``adjustments`` are entries (month, ledger, debit or credit, reason) added to a month's trial balance before its statements are built.
    """
    try:
        mapping = body.get("mapping") or {}
        bad = sorted({str(m.get("section")) for m in mapping.values() if m.get("section") not in (None, "") and m.get("section") not in tb_mapping.SECTIONS})
        if bad:
            raise ValueError(f"unknown section(s): {', '.join(bad)}. Use one of: {', '.join(tb_mapping.SECTIONS)}")
        mapping = {n: m for n, m in mapping.items() if m.get("section")}
        raw_periods = body.get("periods")
        if not isinstance(raw_periods, list) or not raw_periods:
            raise ValueError("periods must be a non-empty list")
        built = []
        for item in raw_periods:
            label = trial_balance.normalize_month(item.get("period"))
            if not label:
                raise ValueError(f"{item.get('period')!r} is not a month: use something like Aug-26.")
            accs = [{"name": str(a["name"]).strip(), "code": str(a.get("code", "")), "group": str(a.get("group", "")),
                     "debit": budget.to_decimal(a.get("debit"), "debit"), "credit": budget.to_decimal(a.get("credit"), "credit")} for a in item["accounts"]]
            if not accs or any(not a["name"] for a in accs):
                raise ValueError(f"{label}: accounts must be a non-empty list with a name on every row")
            built.append((label, accs))
        labels = [b[0] for b in built]
        if len(set(labels)) != len(labels):
            raise ValueError("the same month appears twice in this upload")
        built.sort(key=lambda b: trial_balance.month_key(b[0]))
        adjs = adjustments.normalise(body.get("adjustments"), user["username"])
        unknown = sorted({a["period"] for a in adjs} - set(labels))
        if unknown:
            raise ValueError(f"adjustment(s) for {', '.join(unknown)}, which is not one of the months being built")
        basis, fy_start = body.get("basis", "month"), int(body.get("fy_start", 1))
        results = []
        store = _datasets()
        title = str(body.get("title") or "Trial balance report").strip()[:100]
        add = body.get("mode") == "add"
        lock = store._lock
        with lock:
            if add:
                active = store.ensure_seeded(demo_data)
                rec = store.get(active)
                if body.get("dataset_id") and body["dataset_id"] != active:
                    raise HTTPException(status_code=409, detail="The active dataset was changed since you opened this page. Reload and try again.")
                _check_unchanged(rec, body.get("expected_updated_at"))
                if not rec["data"].get("tb_periods"):
                    raise ValueError("The active dataset was not built from trial balances, so months cannot be added to it. Build a new dataset instead.")
                data = rec["data"]
            else:
                data = None
            for label, accs in built:
                adjusted = adjustments.apply(accs, adjs, label)
                stm = tb_mapping.build_statements(adjusted, mapping, gross=body.get("presentation", "gross") == "gross")
                if not stm["pl"]:
                    raise ValueError(f"{label}: no income or expense ledger is mapped, so there is nothing to report. Place the ledgers first.")
                t = adjustments.totals(adjusted)
                data = tb_mapping.merge_period(data, label, stm, {"debit": t["debit"], "credit": t["credit"]}, title=title, basis=basis, fy_start=fy_start)
                results.append({"period": label, "income": stm["income"], "expenses": stm["expenses"], "profit": stm["profit"], "unmapped": stm["unmapped"],
                                "unmapped_accounts": stm["unmapped_accounts"], "balanced": abs(t["difference"]) <= Decimal("0.5"), "difference": t["difference"],
                                "balance_sheet": stm["balance_sheet"]})
            data["adjustments"] = adjustments.merge_into(data.get("adjustments"), adjs, set(labels))
            data = _validated(data)
            if add:
                store.save(active, data, title=rec["title"])
                ds_id, ds_title = active, rec["title"]
            else:
                rec = store.create(title, data)
                store.activate(rec["id"])
                ds_id, ds_title = rec["id"], rec["title"]
        remembered = _mapping_store().remember(mapping) if body.get("remember", True) else 0
    except HTTPException:
        raise
    except (ValueError, KeyError, TypeError, DatasetError) as exc:
        raise _bad(exc) from None
    return _json({"id": ds_id, "title": ds_title, "periods": results, "remembered": remembered, "adjustments": len(adjs)}, 201)


@router.post("/api/insights/budget/apply-monthly")
def api_budget_apply_monthly(body: dict, user: dict = Depends(require("edit"))):
    """Fill per-month budgets on a dataset that has monthly figures, from confirmed budget matches. Returns the updated dataset (not saved)."""
    try:
        rows = [{"line": r["line"], "amounts": {m: budget.to_decimal(v) for m, v in r["amounts"].items()}} for r in body["rows"]]
        data = body["data"]
        lines, months, skipped, ignored = budget.apply_budget_monthly(data["lines"], rows, body.get("confirmed") or {}, allowed_months=data.get("months") or [])
    except (ValueError, KeyError, TypeError) as exc:
        raise _bad(exc) from None
    return _json({"data": {**data, "lines": lines}, "months_filled": months, "not_months": skipped, "ignored_months": ignored})


# -- review and sign-off ------------------------------------------------------------------------------------------

def _rid(report_id: str) -> str:
    if not _RID.match(report_id):
        raise HTTPException(status_code=422, detail="report id may use letters, digits, . : _ - (max 128)")
    return report_id


def _report_data(report_id: str) -> dict:
    """The data a review is about, loaded **from the saved dataset named in the report id** (``<dataset>:<months>``).

    The request never supplies it: if it did, an approver could send a clean dataset and approve a bad one.
    """
    dataset_id, _, rest = report_id.partition(":")
    try:
        data = copy.deepcopy(_datasets().get(dataset_id)["data"])
    except DatasetError:
        raise HTTPException(status_code=404, detail="There is no saved dataset for this report.") from None
    if rest and rest != "all":
        picked, months = [m for m in rest.split("_") if m], data.get("months") or []      # the page joins the months with "_" ("+" is not allowed in an id)
        bad = [m for m in picked if m not in months]
        if bad:
            raise HTTPException(status_code=422, detail=f"unknown period month(s): {', '.join(bad)}")
        data["period_months"] = picked
    return data


def _fingerprint(data: dict) -> str:
    """What a decision is about: the figures of the period on screen (and the trial balance and FX behind them), not the whole file.

    Adding next month's trial balance must not invalidate this month's approval, so only the selected period counts.
    """
    res = run_analysis(data)
    key = (res["period_months"] or [""])[-1]
    return data_hash({"rows": [(r["line"], r["section"], str(r["actual"]), str(r["budget"])) for r in res["bva"]["rows"]], "period": res["period_months"],
                      "tolerance": str(res["bva"]["tolerance_pct"]), "tb": (data.get("tb_periods") or {}).get(key), "fx": data.get("fx_lines"),
                      "flat": {k: data.get(k) for k in ("tb", "balance_sheet", "mapped", "unmapped")}})


@router.get("/api/insights/review/{report_id}")
def api_review_get(report_id: str, user: dict = Depends(require("view"))):
    return _json(_review_store().status(_rid(report_id)))


def _stale_aware_status(rid: str) -> dict:
    try:
        return _review_store().status(rid, _fingerprint(_report_data(rid)))
    except (ValueError, KeyError, TypeError) as exc:
        raise _bad(exc) from None


@router.post("/api/insights/review/{report_id}/status")
def api_review_status(report_id: str, body: dict, user: dict = Depends(require("view"))):
    """Status, marked stale if the saved figures differ from what was approved. (Anything in ``body`` is ignored.)"""
    return _json(_stale_aware_status(_rid(report_id)))


@router.post("/api/insights/review/{report_id}/comment")
def api_review_comment(report_id: str, body: dict, user: dict = Depends(require("comment"))):
    rid = _rid(report_id)
    try:
        _review_store().comment(rid, user["username"], body.get("text", ""), body.get("line"))
    except ReviewError as exc:
        raise _bad(exc, 400) from None
    return _json(_stale_aware_status(rid))


_ACTION_PERMISSION = {"submit": "submit", "approve": "decide", "reject": "decide", "reopen": "decide"}


@router.post("/api/insights/review/{report_id}/{action}")
def api_review_act(report_id: str, action: str, request: Request, body: dict):
    permission = _ACTION_PERMISSION.get(action)
    if permission is None:
        raise HTTPException(status_code=400, detail=f"Unknown action {action!r}. Use submit, approve, reject or reopen.")
    user = require(permission)(request)
    rid = _rid(report_id)
    data = _report_data(rid)
    try:
        analysis_result = run_analysis(data)                 # the checks come from the SAVED data, the same figures the report shows
        res = _review_store().act(rid, action, user["username"], body.get("comment", ""), _fingerprint(data), analysis_result["checks"])
    except ReviewError as exc:
        raise _bad(exc, 400) from None
    except (ValueError, KeyError, TypeError) as exc:
        raise _bad(exc) from None
    return _json(res)


# -- the app itself (public: it has to load to show the sign-in screen; every API above needs a session) ------------

def _asset(name: str, media: str) -> Response:
    path = _static / name
    if not path.exists():
        raise HTTPException(status_code=404, detail="not found")
    return Response(path.read_text(encoding="utf-8"), media_type=media, headers={"Cache-Control": "no-store"})


@router.get("/insights", response_class=HTMLResponse)
def insights_page():
    return _asset("index.html", "text/html; charset=utf-8")


@router.get("/insights/app.js")
def insights_js():
    return _asset("app.js", "application/javascript; charset=utf-8")


@router.get("/insights/app.css")
def insights_css():
    return _asset("app.css", "text/css; charset=utf-8")

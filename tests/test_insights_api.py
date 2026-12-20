"""The insights HTTP API and app: the single local user, saved datasets, analysis, budget import and review.

Runs on a minimal FastAPI app so it needs nothing outside this repo. Every test has its own data folder (see conftest), so
its own datasets and review log. There is no sign-in: every request is the one local user.
"""

import io

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook

from yoraito_reporting.web.insights import router

app = FastAPI()
app.include_router(router)


@pytest.fixture(autouse=True)
def env(monkeypatch):
    monkeypatch.delenv("YORAITO_USER", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_MODEL", raising=False)


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def team(client):
    """Older tests were written for several signed-in roles. There is one local user now, so every role is the same client."""
    return {role: client for role in ("admin", "preparer", "approver", "viewer")}


def demo(c, broken=False):
    return c.get("/api/insights/demo", params={"broken": broken}).json()


# -- the single local user ----------------------------------------------------------------------------------------

def test_there_is_no_sign_in_and_me_reports_the_local_user():
    c = TestClient(app)
    me = c.get("/api/auth/me").json()
    assert me["authenticated"] is True and me["user"]["username"] == "me" and "decide" in me["user"]["permissions"]
    assert c.post("/api/auth/login", json={"username": "admin", "password": "x"}).status_code in (404, 405)     # the endpoints are gone
    assert c.get("/api/auth/users").status_code == 404


def test_the_local_user_name_can_be_set_for_the_review_log(monkeypatch):
    monkeypatch.setenv("YORAITO_USER", "Asha")
    assert TestClient(app).get("/api/auth/me").json()["user"]["username"] == "Asha"


def test_every_endpoint_works_without_a_session(client):
    assert client.get("/api/insights/workspace").status_code == 200
    assert client.get("/api/insights/demo").status_code == 200
    assert client.post("/api/insights/analyze", json=demo(client)).status_code == 200
    assert client.get("/api/insights/review/sample:Aug-26").status_code == 200


def test_the_app_shell_loads(client):
    for path, media in (("/insights", "text/html"), ("/insights/app.js", "javascript"), ("/insights/app.css", "text/css")):
        r = client.get(path)
        assert r.status_code == 200 and media in r.headers["content-type"] and r.headers["cache-control"] == "no-store"
    page = client.get("/insights/app.js").text
    assert "renderLogin" not in page and "/api/auth/login" not in page and "viewUsers" not in page      # the old screens are really gone


def test_cross_site_requests_are_refused(client):
    r = client.post("/api/insights/analyze", json=demo(client), headers={"Origin": "https://evil.example"})
    assert r.status_code == 403 and "Cross-site" in r.json()["detail"]
    same = client.post("/api/insights/analyze", json=demo(client), headers={"Origin": "http://testserver"})
    assert same.status_code == 200
    assert client.put("/api/insights/ai/settings", json={"enabled": False}, headers={"Origin": "https://evil.example"}).status_code == 403


# -- datasets ----------------------------------------------------------------------------------------------------

def test_the_workspace_opens_on_the_seeded_sample(client):
    w = client.get("/api/insights/workspace").json()
    assert w["active_id"] == "sample" and w["demo"] is True and w["user"]["username"] == "me"
    assert [d["id"] for d in w["datasets"]] == ["sample"] and len(w["data"]["lines"]) == 14


def test_saving_validates_activates_and_lists(client):
    client.get("/api/insights/workspace")                                  # the app always opens the workspace first (this seeds the sample)
    bad = client.post("/api/insights/datasets", json={"title": "Bad", "data": {"lines": []}})
    assert bad.status_code == 422
    assert client.post("/api/insights/datasets", json={"title": "x", "data": "text"}).status_code == 422
    good = {"lines": [{"line": "Sales", "section": "income", "actual": 100, "budget": 90}, {"line": "Rent", "section": "expense", "actual": 40, "budget": 40}]}
    r = client.post("/api/insights/datasets", json={"title": "My books", "data": good})
    assert r.status_code == 201 and r.json() == {"id": "my-books", "title": "My books"}
    w = client.get("/api/insights/workspace").json()
    assert w["active_id"] == "my-books" and w["demo"] is False and {d["id"] for d in w["datasets"]} == {"sample", "my-books"}
    assert client.put("/api/insights/datasets/my-books", json={"data": {**good, "tolerance_pct": 10}}).status_code == 200
    assert client.put("/api/insights/datasets/ghost", json={"data": good}).status_code == 404
    assert client.get("/api/insights/datasets/my-books").json()["data"]["tolerance_pct"] == 10


def test_activate_and_delete_rules_over_http(client):
    client.get("/api/insights/workspace")
    good = {"lines": [{"line": "Sales", "section": "income", "actual": 100, "budget": 90}]}
    client.post("/api/insights/datasets", json={"title": "Second", "data": good})
    assert client.delete("/api/insights/datasets/second").status_code == 400                      # it is the active one
    assert client.post("/api/insights/datasets/sample/activate").status_code == 200
    assert client.delete("/api/insights/datasets/second").status_code == 200
    assert client.post("/api/insights/datasets/second/activate").status_code == 404
    assert client.get("/api/insights/datasets/..%2Fusers").status_code in (404, 422)


# -- analysis ----------------------------------------------------------------------------------------------------

def test_analyze_the_demo_gives_everything_the_ui_needs(client):
    r = client.post("/api/insights/analyze", json=demo(client))
    assert r.status_code == 200
    out = r.json()
    assert set(out) >= {"bva", "groups", "ratios", "fx", "checks", "narrative", "mom", "trend", "line_months", "period_months"}
    assert out["bva"]["income"]["actual"] == "171800.00" and out["bva"]["net"]["status"] == "adverse"          # amounts are exact strings
    assert out["checks"]["gate_open"] is True and out["checks"]["warn"] == 2 and out["fx"]["total"]["total_variance"] == "4340.00"
    assert [t["month"] for t in out["trend"]] == ["Jun-26", "Jul-26", "Aug-26"] and out["trend"][2]["net_actual"] == "1900.00"
    assert [m["month"] for m in out["line_months"]["Travel"]] == ["Jun-26", "Jul-26", "Aug-26"] and out["line_months"]["Travel"][2]["variance"] == "6500.00"
    assert "Biggest drag on profit: Cost of goods sold" in out["narrative"]


def test_choosing_months_changes_the_numbers(client):
    d = demo(client)
    d["period_months"] = ["Jun-26", "Jul-26", "Aug-26"]
    assert client.post("/api/insights/analyze", json=d).json()["bva"]["net"]["actual"] == "31050.00"
    d["period_months"] = ["Nov-26"]
    assert client.post("/api/insights/analyze", json=d).status_code == 422


def test_a_data_error_closes_the_gate(client):
    out = client.post("/api/insights/analyze", json=demo(client, True)).json()["checks"]
    assert out["gate_open"] is False and out["critical"] == 1 and "out by 5,000.00" in out["blockers"][0]


@pytest.mark.parametrize("body", [{}, {"lines": []}, {"lines": "x"}, {"lines": [{"line": "a", "section": "assets", "actual": 1, "budget": 1}]},
                                  {"lines": [{"line": "a", "section": "income", "actual": "zzz", "budget": 1}]}])
def test_bad_input_is_a_422_with_a_reason(client, body):
    r = client.post("/api/insights/analyze", json=body)
    assert r.status_code == 422 and isinstance(r.json()["detail"], str) and r.json()["detail"]


def test_run_rate_is_returned_when_asked_for(client):
    d = demo(client)
    d["months_elapsed"] = 3
    assert client.post("/api/insights/analyze", json=d).json()["run_rate"]["income"]["annualised"] == "687200.00"


def test_mis_workbook_download(client):
    r = client.post("/api/insights/report/mis", json=demo(client))
    assert r.status_code == 200 and "spreadsheetml" in r.headers["content-type"] and "mis-report.xlsx" in r.headers["content-disposition"]
    assert load_workbook(io.BytesIO(r.content)).sheetnames == ["Summary", "P&L", "Drivers", "% of revenue", "Revenue FX", "Checks"]
    assert client.post("/api/insights/report/mis", json={}).status_code == 422


# -- budget files ------------------------------------------------------------------------------------------------

def budget_book():
    wb = Workbook()
    ws = wb.active
    ws.title = "Budget"
    for row in (["Annual budget"], ["Item", "Aug-26", "Sep-26"], ["Product sales", 120000, 125000], ["Salary", 52000, 52000], ["Mystery", 1, 1]):
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def upload(c, content, names='["Product sales", "Salaries", "Rent"]'):
    return c.post("/api/insights/budget/upload", data={"actual_names": names}, files={"file": ("b.xlsx", io.BytesIO(content), "application/octet-stream")})


def test_budget_upload_proposes_matches_and_apply_fills_the_budget(team):
    r = upload(team["preparer"], budget_book())
    assert r.status_code == 200
    out = r.json()
    assert out["months"] == ["Aug-26", "Sep-26"]
    p = {x["budget_line"]: x for x in out["proposals"]}
    assert p["Product sales"]["method"] == "exact" and p["Salary"]["match"] == "Salaries" and p["Mystery"]["match"] is None
    lines = [{"line": "Product sales", "section": "income", "actual": 130000, "budget": 0}, {"line": "Salaries", "section": "expense", "actual": 53000, "budget": 0}]
    a = team["preparer"].post("/api/insights/budget/apply", json={"rows": out["rows"], "lines": lines, "confirmed": {"Product sales": "Product sales", "Salary": "Salaries"}, "months": ["Aug-26"]})
    assert [(l["line"], l["budget"]) for l in a.json()["lines"]] == [("Product sales", "120000"), ("Salaries", "52000")]


def test_budget_upload_rejects_bad_files_and_arguments(client):
    assert upload(client, b"not an excel file").status_code == 422
    empty = Workbook()
    empty.active.append(["nothing", "useful"])
    buf = io.BytesIO()
    empty.save(buf)
    r = upload(client, buf.getvalue())
    assert r.status_code == 422 and "No budget table" in r.json()["detail"]
    assert upload(client, budget_book(), names="not json").status_code == 422
    assert upload(client, budget_book(), names='{"a": 1}').status_code == 422
    assert client.post("/api/insights/budget/apply", json={"lines": []}).status_code == 422


# -- review and sign-off -----------------------------------------------------------------------------------------

RID = "sample:Aug-26"                                   # <dataset id>:<months>: the server loads that saved data itself


def review(c, action, rid=RID, **body):
    return c.post(f"/api/insights/review/{rid}/{action}", json=body)


def open_workspace(team):
    team["admin"].get("/api/insights/workspace")      # opens the app, which saves the sample dataset the reviews are about


def test_review_flow_records_the_local_user(team):
    open_workspace(team)
    c = team["admin"]
    assert c.get(f"/api/insights/review/{RID}").json()["status"] == "pending"
    assert "must be submitted" in review(c, "approve", comment="too early").json()["detail"]
    assert review(c, "submit").json()["status"] == "submitted"
    assert "warning" in review(c, "approve").json()["detail"]                                           # the sample has warnings: a comment is required
    ok = review(c, "approve", comment="Travel spike is the annual conference")
    s = ok.json()
    assert ok.status_code == 200 and s["status"] == "approved" and s["prepared_by"] == "me" and s["approved_by"] == "me"
    assert s["four_eyes"] is False                                                                       # honestly reported: one person did both
    assert [a["actor"] for a in s["audit"]][:2] == ["me", "me"]


def test_one_person_may_prepare_and_approve_because_there_is_only_one_user(team):
    open_workspace(team)
    assert review(team["admin"], "submit").json()["prepared_by"] == "me"
    r = review(team["admin"], "approve", comment="looks fine to me")
    assert r.status_code == 200 and r.json()["status"] == "approved"


def test_the_actor_cannot_be_forged_from_the_request(team):
    open_workspace(team)
    r = team["preparer"].post(f"/api/insights/review/{RID}/submit", json={"actor": "ben", "reviewer": "ben"})
    assert r.json()["prepared_by"] == "me"


def test_the_request_cannot_supply_the_data_that_is_being_approved(team):
    """The checks run on the SAVED dataset: posting a clean copy of the figures must not let a bad dataset through."""
    admin = team["admin"]
    assert admin.post("/api/insights/datasets", json={"title": "Bad books", "data": demo(admin, True)}).status_code == 201
    rid = "bad-books:Aug-26"
    assert review(team["admin"], "submit", rid).status_code == 200
    r = review(team["admin"], "approve", rid, comment="please", data=demo(admin), lines=demo(admin)["lines"])    # a clean copy sent along
    assert r.status_code == 400 and "critical check fails" in r.json()["detail"] and "Trial balance" in r.json()["detail"]
    assert team["admin"].get(f"/api/insights/review/{rid}").json()["status"] == "submitted"


def test_stale_detection_when_the_saved_numbers_move_but_not_when_another_month_is_added(team):
    open_workspace(team)
    admin = team["admin"]
    review(team["preparer"], "submit")
    review(team["approver"], "approve", comment="ok")
    status = lambda: team["viewer"].post(f"/api/insights/review/{RID}/status", json={}).json()          # noqa: E731
    assert status()["status"] == "approved"
    original = admin.get("/api/insights/workspace").json()
    data = original["data"]
    more = {**data, "months": [*data["months"], "Sep-26"], "lines": [{**l, "months": {**l["months"], "Sep-26": {"actual": 1, "budget": 1}}} for l in data["lines"]]}
    assert admin.put("/api/insights/datasets/sample", json={"data": more}).status_code == 200
    assert status()["status"] == "approved"                                                              # next month's figures do not undo this month's approval
    changed = {**data, "lines": [{**data["lines"][0], "months": {**data["lines"][0]["months"], "Aug-26": {"actual": 1, "budget": 115000}}}, *data["lines"][1:]]}
    assert admin.put("/api/insights/datasets/sample", json={"data": changed}).status_code == 200
    s = status()
    assert s["status"] == "pending" and s["stale"] is True and "changed after it was approved" in s["reset_reason"]


def test_review_is_blocked_by_a_critical_check(team):
    admin = team["admin"]
    admin.post("/api/insights/datasets", json={"title": "Bad books", "data": demo(admin, True)})
    review(team["preparer"], "submit", "bad-books:Aug-26")
    r = review(team["approver"], "approve", "bad-books:Aug-26", comment="please")
    assert r.status_code == 400 and "critical check fails" in r.json()["detail"] and "Trial balance" in r.json()["detail"]
    assert admin.get("/api/insights/review/bad-books:Aug-26").json()["status"] == "submitted"


def test_review_validation(team):
    open_workspace(team)
    assert review(team["admin"], "bless").status_code == 400
    assert team["admin"].get("/api/insights/review/bad id!").status_code == 422
    assert review(team["admin"], "reject", comment="no").status_code == 400                              # nothing submitted yet
    assert review(team["admin"], "submit", "no-such-dataset:Aug-26").status_code == 404
    assert review(team["admin"], "submit", "sample:Nov-26").status_code == 422                           # a month the dataset does not have


def test_comments_are_attributed_to_the_local_user(team):
    open_workspace(team)
    r = team["preparer"].post(f"/api/insights/review/{RID}/comment", json={"text": "Chased the invoice", "line": "Travel"})
    c = r.json()["comments"][0]
    assert r.status_code == 200 and c["author"] == "me" and c["line"] == "Travel" and r.json()["audit"][0]["action"] == "comment"
    assert team["preparer"].post(f"/api/insights/review/{RID}/comment", json={"text": "  "}).status_code == 400


def test_the_app_files_are_wired_to_the_api():
    c = TestClient(app)
    js = c.get("/insights/app.js").text
    for path in ("/api/auth/me", "/api/insights/ai/settings", "/api/insights/ai/chat", "/api/insights/workspace", "/api/insights/analyze", "/api/insights/report/mis", "/api/insights/budget/upload",
                 "/api/insights/review/", "/api/insights/datasets", "/api/insights/tb/parse", "/api/insights/tb/build", "/api/insights/tb/sample",
                 "/api/insights/budget/apply-monthly"):
        assert path in js, path
    assert "innerHTML" not in js                                                                       # all text goes through textContent
    for needle in ("chartWaterfall", "chartDonut", "chartBars", "chartHBars", "tbPane", "tileDialog"):   # the report charts and the trial balance flow are present
        assert needle in js, needle
    assert '<script src="/insights/app.js">' in c.get("/insights").text


def test_the_review_log_names_the_computer_user_unless_yoraito_user_is_set(monkeypatch):
    from yoraito_reporting import auth
    monkeypatch.setattr("getpass.getuser", lambda: "priya")
    assert auth.local_user()["username"] == "priya"
    monkeypatch.setenv("YORAITO_USER", "Priya Shah")
    assert auth.local_user()["username"] == "Priya Shah"
    monkeypatch.delenv("YORAITO_USER")

    def no_login():
        raise OSError("no login name")
    monkeypatch.setattr("getpass.getuser", no_login)
    assert auth.local_user()["username"] == "me"


def test_the_sample_has_a_balance_sheet_and_cash_flow_that_tie_to_its_pnl():
    from decimal import Decimal
    from yoraito_reporting.web.insights import demo_data, run_analysis
    data = demo_data()
    res = run_analysis(data)
    bs = res["balance_sheet"]["totals"]
    assert Decimal(bs["assets"]) == Decimal(bs["liabilities"]) + Decimal(bs["equity"])
    profit = res["bva"]["income"]["actual"] - res["bva"]["expenses"]["actual"]
    assert Decimal(data["tb_periods"]["Aug-26"]["period_profit"]) == profit                 # the same profit as the sample P&L
    cf = res["cash_flow"]
    assert cf["previous_period"] == "Jul-26" and cf["unexplained"] == 0 and cf["net_change"] == cf["actual_change"]
    assert res["checks"]["gate_open"] is True and run_analysis(demo_data(broken=True))["checks"]["gate_open"] is False


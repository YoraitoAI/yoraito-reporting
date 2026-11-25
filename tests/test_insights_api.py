"""The insights HTTP API and page, on a minimal app so the tests need nothing outside this repo."""

import io

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook

from yoraito_reporting.web.insights import router

app = FastAPI()
app.include_router(router)
client = TestClient(app)


def demo(broken=False):
    return client.get("/api/insights/demo", params={"broken": broken}).json()


def test_demo_data_and_the_broken_variant():
    clean, broken = demo(), demo(True)
    assert len(clean["lines"]) == 14 and clean["tb"]["debit"] == clean["tb"]["credit"]
    assert broken["tb"]["debit"] != broken["tb"]["credit"]


def test_analyze_the_demo_gives_everything_the_ui_needs():
    r = client.post("/api/insights/analyze", json=demo())
    assert r.status_code == 200
    out = r.json()
    assert set(out) >= {"bva", "groups", "ratios", "fx", "checks", "narrative", "mom", "period_months"}
    assert out["period_months"] == ["Aug-26"]
    assert out["bva"]["income"]["actual"] == "171800.00" and out["bva"]["net"]["status"] == "adverse"      # amounts are exact strings
    assert out["checks"]["gate_open"] is True and out["checks"]["warn"] == 2
    assert any(s["line"] == "Travel" for c in out["checks"]["checks"] if c["id"] == "mom_spikes" for s in c["values"]["spikes"])
    assert "Biggest drag on profit: Cost of goods sold" in out["narrative"]
    assert out["fx"]["total"]["total_variance"] == "4340.00"


def test_choosing_months_changes_the_numbers():
    d = demo()
    d["period_months"] = ["Jun-26", "Jul-26", "Aug-26"]
    ytd = client.post("/api/insights/analyze", json=d).json()
    assert ytd["bva"]["net"]["actual"] == "31050.00" and ytd["period_months"] == ["Jun-26", "Jul-26", "Aug-26"]
    d["period_months"] = ["Nov-26"]
    assert client.post("/api/insights/analyze", json=d).status_code == 422


def test_a_data_error_closes_the_gate():
    out = client.post("/api/insights/analyze", json=demo(True)).json()["checks"]
    assert out["gate_open"] is False and out["critical"] == 1 and "out by 5,000.00" in out["blockers"][0]


@pytest.mark.parametrize("body", [{}, {"lines": []}, {"lines": "x"}, {"lines": [{"line": "a", "section": "assets", "actual": 1, "budget": 1}]},
                                  {"lines": [{"line": "a", "section": "income", "actual": "zzz", "budget": 1}]}])
def test_bad_input_is_a_422_with_a_reason(body):
    r = client.post("/api/insights/analyze", json=body)
    assert r.status_code == 422 and isinstance(r.json()["detail"], str) and r.json()["detail"]


def test_run_rate_is_returned_when_asked_for():
    d = demo()
    d["months_elapsed"] = 3
    assert client.post("/api/insights/analyze", json=d).json()["run_rate"]["income"]["annualised"] == "687200.00"


def test_mis_workbook_download():
    r = client.post("/api/insights/report/mis", json=demo())
    assert r.status_code == 200 and "spreadsheetml" in r.headers["content-type"] and "mis-report.xlsx" in r.headers["content-disposition"]
    wb = load_workbook(io.BytesIO(r.content))
    assert wb.sheetnames == ["Summary", "P&L", "Drivers", "% of revenue", "Revenue FX", "Checks"]
    assert client.post("/api/insights/report/mis", json={}).status_code == 422


def budget_book():
    wb = Workbook()
    ws = wb.active
    ws.title = "Budget"
    for row in (["Annual budget"], ["Item", "Aug-26", "Sep-26"], ["Product sales", 120000, 125000], ["Salary", 52000, 52000], ["Mystery", 1, 1]):
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def upload(content, names='["Product sales", "Salaries", "Rent"]', filename="b.xlsx"):
    return client.post("/api/insights/budget/upload", data={"actual_names": names}, files={"file": (filename, io.BytesIO(content), "application/octet-stream")})


def test_budget_upload_proposes_matches_and_apply_fills_the_budget():
    r = upload(budget_book())
    assert r.status_code == 200
    out = r.json()
    assert out["months"] == ["Aug-26", "Sep-26"]
    p = {x["budget_line"]: x for x in out["proposals"]}
    assert p["Product sales"]["method"] == "exact" and p["Salary"]["match"] == "Salaries" and p["Mystery"]["match"] is None
    lines = [{"line": "Product sales", "section": "income", "actual": 130000, "budget": 0}, {"line": "Salaries", "section": "expense", "actual": 53000, "budget": 0}]
    a = client.post("/api/insights/budget/apply", json={"rows": out["rows"], "lines": lines, "confirmed": {"Product sales": "Product sales", "Salary": "Salaries"}, "months": ["Aug-26"]})
    assert a.status_code == 200
    assert [(l["line"], l["budget"]) for l in a.json()["lines"]] == [("Product sales", "120000"), ("Salaries", "52000")]


def test_budget_upload_rejects_bad_files_and_arguments():
    assert upload(b"not an excel file").status_code == 422
    empty = Workbook()
    empty.active.append(["nothing", "useful"])
    buf = io.BytesIO()
    empty.save(buf)
    r = upload(buf.getvalue())
    assert r.status_code == 422 and "No budget table" in r.json()["detail"]
    assert upload(budget_book(), names="not json").status_code == 422
    assert upload(budget_book(), names='{"a": 1}').status_code == 422
    assert client.post("/api/insights/budget/apply", json={"lines": []}).status_code == 422


def review(action, data=None, **body):
    return client.post(f"/api/insights/review/Q3-report/{action}", json={"data": data if data is not None else demo(), **body})


def test_review_flow_end_to_end_with_the_gate_and_stale_detection():
    assert client.get("/api/insights/review/Q3-report").json()["status"] == "pending"
    assert review("approve", actor="Ben").status_code == 400                                   # demo has warnings: a comment is required
    assert "warning" in review("approve", actor="Ben").json()["detail"]
    assert review("submit", actor="Asha").json()["status"] == "submitted"
    ok = review("approve", actor="Ben", comment="Travel spike is the annual conference")
    assert ok.status_code == 200 and ok.json()["status"] == "approved" and ok.json()["four_eyes"] is True
    changed = demo()
    changed["lines"][0]["months"]["Aug-26"]["actual"] = 1                                      # the numbers moved after approval
    stale = client.post("/api/insights/review/Q3-report/status", json={"data": changed}).json()
    assert stale["status"] == "pending" and stale["stale"] is True
    assert client.post("/api/insights/review/Q3-report/status", json={"data": demo()}).json()["status"] == "approved"


def test_review_is_blocked_by_a_critical_check():
    r = review("approve", demo(True), actor="Ben", comment="please")
    assert r.status_code == 400 and "critical check fails" in r.json()["detail"] and "Trial balance" in r.json()["detail"]
    assert client.get("/api/insights/review/Q3-report").json()["status"] == "pending"


def test_review_validation():
    assert review("approve", actor="").status_code == 400                                      # no name
    assert client.post("/api/insights/review/Q3-report/bless", json={"data": demo(), "actor": "A"}).status_code == 400
    assert client.get("/api/insights/review/bad id!").status_code == 422
    assert client.post("/api/insights/review/Q3-report/approve", json={"actor": "A", "comment": "x"}).status_code == 400    # no data, no checks
    assert review("reject", actor="Ben", comment="no").status_code == 400                      # nothing submitted yet


def test_comments_and_audit_are_returned():
    r = client.post("/api/insights/review/Q3-report/comment", json={"actor": "Asha", "text": "Chased the invoice", "line": "Travel", "data": demo()})
    assert r.status_code == 200 and r.json()["comments"][0]["text"] == "Chased the invoice" and r.json()["audit"][0]["action"] == "comment"
    assert client.post("/api/insights/review/Q3-report/comment", json={"actor": "", "text": "x"}).status_code == 400


def test_the_page_is_served_and_wired_to_the_api():
    r = client.get("/insights")
    assert r.status_code == 200 and "Budget vs actual" in r.text
    for path in ("/api/insights/analyze", "/api/insights/demo", "/api/insights/report/mis", "/api/insights/budget/upload", "/api/insights/review/"):
        assert path in r.text, path

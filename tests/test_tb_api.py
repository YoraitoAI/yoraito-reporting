"""Trial balance -> MIS over HTTP: upload, mapping proposals, building the dataset, more months, remembered choices, monthly budgets.

Reuses the sign-in fixtures of test_insights_api (admin plus one signed-in client per role).
"""

import io

import pytest

from test_insights_api import client, env, team  # noqa: F401  (pytest fixtures)


def sample_tb(c, period="Aug-26"):
    return c.get("/api/insights/tb/sample", params={"period": period}).content


def parse_tb(c, content, name="trial-balance-Aug-26.csv"):
    return c.post("/api/insights/tb/parse", files={"file": (name, io.BytesIO(content), "text/csv")})


def accepted_mapping(parsed):
    return {a["name"]: {"section": a["section"], "group": a["group"], "line": a["line"]} for a in parsed["accounts"] if a["section"]}


def build_tb(c, parsed, mapping=None, **extra):
    body = {"accounts": [{k: a[k] for k in ("name", "code", "group", "debit", "credit")} for a in parsed["accounts"]],
            "mapping": mapping if mapping is not None else accepted_mapping(parsed), "period": parsed["period_guess"], "title": "Acme Ltd", **extra}
    return c.post("/api/insights/tb/build", json=body)


def test_the_sample_trial_balance_is_a_download_anyone_signed_in_can_get(team):
    for c in team.values():
        r = c.get("/api/insights/tb/sample")
        assert r.status_code == 200 and "text/csv" in r.headers["content-type"] and "trial-balance-Aug-26.csv" in r.headers["content-disposition"]
    assert b"Account Code,Account Name,Group,Debit,Credit" in team["viewer"].get("/api/insights/tb/sample", params={"period": "Jun-26"}).content


def test_uploading_a_trial_balance_returns_layout_totals_and_proposals(team):
    r = parse_tb(team["preparer"], sample_tb(team["admin"]))
    assert r.status_code == 200
    out = r.json()
    assert out["period_guess"] == "Aug-26" and out["layout"]["mode"] == "debit_credit" and out["layout"]["headers"]["debit"] == "Debit" and out["skipped"] == ["Total"]
    assert out["totals"] == {"debit": "394200.00", "credit": "394200.00", "difference": "0.00", "accounts": 23, "balanced": True} and out["warnings"] == []
    by = {a["name"]: a for a in out["accounts"]}
    assert by["Salaries and wages"]["section"] == "expense" and by["Salaries and wages"]["group"] == "Employee cost" and by["Salaries and wages"]["method"] == "name-rule"
    assert by["Sundry ledger X"]["confidence"] < 0.8 and set(out["sections"]) == {"income", "expense", "asset", "liability", "equity", "ignore"}
    assert parse_tb(team["viewer"], sample_tb(team["admin"])).status_code == 403 and parse_tb(team["approver"], sample_tb(team["admin"])).status_code == 403


@pytest.mark.parametrize("content, message", [(b"just some text\nwith no table", "Could not find the table"), (b"Account,Debit,Credit\nCash,0,0\n", "no accounts with a balance")])
def test_a_file_that_is_not_a_trial_balance_is_refused_with_a_reason(client, content, message):
    r = parse_tb(client, content, "x.csv")
    assert r.status_code == 422 and message in r.json()["detail"]
    assert parse_tb(client, b"\xd0\xcf\x11\xe0", "old.xls").status_code == 422


def test_building_the_mis_creates_an_active_dataset_that_passes_the_checks(team):
    parsed = parse_tb(team["preparer"], sample_tb(team["admin"])).json()
    r = build_tb(team["preparer"], parsed)
    assert r.status_code == 201
    out = r.json()
    assert out["id"] == "acme-ltd" and out["period"] == "Aug-26" and out["remembered"] == 23
    assert out["summary"] == {"income": "171800.00", "expenses": "169900.00", "profit": "1900.00", "period_profit": "1900.00", "basis": "month", "mapped": 23, "unmapped": 0, "unmapped_accounts": [],
                              "balance_sheet": {"assets": "224300.00", "liabilities": "80400.00", "equity": "143900.00", "profit_included": "1900.00"}, "balanced": True}
    ws = team["viewer"].get("/api/insights/workspace").json()
    assert ws["active_id"] == "acme-ltd" and ws["demo"] is False and ws["data"]["months"] == ["Aug-26"] and ws["data"]["period_months"] == ["Aug-26"]
    res = team["viewer"].post("/api/insights/analyze", json=ws["data"]).json()
    assert res["bva"]["income"]["actual"] == "171800.00" and res["bva"]["net"]["actual"] == "1900.00"
    ids = {c["id"]: c["status"] for c in res["checks"]["checks"]}
    assert ids["trial_balance"] == "pass" and ids["balance_sheet"] == "pass" and ids["unmapped_ratio"] == "pass" and res["checks"]["gate_open"] is True


def test_more_months_are_added_to_the_same_dataset_and_give_a_trend(team):
    c = team["preparer"]
    assert build_tb(c, parse_tb(c, sample_tb(c, "Jun-26"), "tb-jun-26.csv").json()).status_code == 201
    assert build_tb(c, parse_tb(c, sample_tb(c, "Jul-26"), "tb-jul-26.csv").json(), mode="add").status_code == 201
    r = build_tb(c, parse_tb(c, sample_tb(c, "Aug-26")).json(), mode="add")
    assert r.status_code == 201 and r.json()["id"] == "acme-ltd"
    data = c.get("/api/insights/workspace").json()["data"]
    assert data["months"] == ["Jun-26", "Jul-26", "Aug-26"] and data["period_months"] == ["Aug-26"] and set(data["tb_periods"]) == {"Jun-26", "Jul-26", "Aug-26"}
    res = c.post("/api/insights/analyze", json={**data, "period_months": ["Jun-26", "Jul-26", "Aug-26"]}).json()
    assert [t["month"] for t in res["trend"]] == ["Jun-26", "Jul-26", "Aug-26"] and res["trend"][2]["net_actual"] == "1900.00" and res["trend"][0]["net_actual"] != res["trend"][2]["net_actual"]
    assert res["checks"]["gate_open"] is True                                                  # the checks use the trial balance of the last month shown


def test_an_unmapped_ledger_is_reported_and_closes_the_sign_off_gate(client):
    parsed = parse_tb(client, sample_tb(client)).json()
    m = accepted_mapping(parsed)
    del m["Sundry ledger X"]
    r = build_tb(client, parsed, m)
    assert r.status_code == 201 and r.json()["summary"]["unmapped_accounts"] == ["Sundry ledger X"] and r.json()["summary"]["expenses"] == "165700.00"
    data = client.get("/api/insights/workspace").json()["data"]
    checks = client.post("/api/insights/analyze", json=data).json()["checks"]
    assert checks["gate_open"] is False and "Assets equal liabilities plus equity" in checks["blockers"][0]       # the missing ledger shows up as an imbalance


def test_a_confirmed_placement_is_remembered_for_the_next_upload(client):
    parsed = parse_tb(client, sample_tb(client)).json()
    m = accepted_mapping(parsed)
    m["Sundry ledger X"] = {"section": "expense", "group": "Marketing", "line": "Brand sundries"}
    assert build_tb(client, parsed, m).status_code == 201
    again = {a["name"]: a for a in parse_tb(client, sample_tb(client, "Jul-26")).json()["accounts"]}["Sundry ledger X"]
    assert (again["method"], again["group"], again["line"], again["confidence"]) == ("saved", "Marketing", "Brand sundries", 1.0)
    assert build_tb(client, parsed, m, remember=False).json()["remembered"] == 0


@pytest.mark.parametrize("change, message", [({"accounts": []}, "non-empty"), ({"period": "Q3"}, "not a month"), ({"mapping": {}}, "nothing to report"),
                                             ({"mapping": {"Cash at bank": {"section": "wizard"}}}, "unknown section"), ({"mode": "add"}, "not built from trial balances")])
def test_build_validation(client, change, message):
    client.get("/api/insights/workspace")
    parsed = parse_tb(client, sample_tb(client)).json()
    body = {"accounts": [{k: a[k] for k in ("name", "code", "group", "debit", "credit")} for a in parsed["accounts"]], "mapping": accepted_mapping(parsed), "period": "Aug-26", "title": "T", **change}
    r = client.post("/api/insights/tb/build", json=body)
    assert r.status_code == 422 and message in r.json()["detail"]


def test_only_editors_can_build(team):
    parsed = parse_tb(team["admin"], sample_tb(team["admin"])).json()
    for role in ("viewer", "approver"):
        assert build_tb(team[role], parsed).status_code == 403


def test_monthly_budget_fills_a_trial_balance_dataset(client):
    build_tb(client, parse_tb(client, sample_tb(client)).json())
    data = client.get("/api/insights/workspace").json()["data"]
    rows = [{"line": "Product sales", "amounts": {"August 2026": "115000", "Sep-26": "118000"}}, {"line": "Heading", "amounts": {"FY total": "9"}}]
    r = client.post("/api/insights/budget/apply-monthly", json={"data": data, "rows": rows, "confirmed": {"Product sales": "Product sales"}})
    assert r.status_code == 200
    out = r.json()
    assert out["months_filled"] == ["Aug-26"] and out["ignored_months"] == ["Sep-26"] and out["data"]["months"] == ["Aug-26"] and out["not_months"] == []
    sales = next(l for l in out["data"]["lines"] if l["line"] == "Product sales")
    assert sales["months"]["Aug-26"]["budget"] == "115000" and sales["months"]["Aug-26"]["actual"] == "131000.00" and "Sep-26" not in sales["months"]                  # a future month in the file does not invent an empty month
    assert client.put("/api/insights/datasets/acme-ltd", json={"data": out["data"]}).status_code == 200
    res = client.post("/api/insights/analyze", json={**out["data"], "period_months": ["Aug-26"]}).json()
    assert next(r for r in res["bva"]["rows"] if r["line"] == "Product sales")["budget"] == "115000.00"
    assert client.post("/api/insights/budget/apply-monthly", json={"rows": []}).status_code == 422

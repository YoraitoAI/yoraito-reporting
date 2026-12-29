"""The accountant's report sheet: its budget columns, matching by account code, and income shown before deducted costs."""

import io
import json
from decimal import Decimal as D

import pytest
from openpyxl import Workbook, load_workbook

from yoraito_reporting import budget_match, full_income, tally_tb
from yoraito_reporting.budget import parse_budget_workbook

from test_insights_api import client, env, team  # noqa: F401  (pytest fixtures)
from test_tally_pack import multi_body, tally_workbook, upload

# the sample trial balance has Consulting Revenue of 6000 and 7000
REPORT = [
    ["Acme: budget vs actuals"], [],
    ["Code", "Particulars", "Apr'26", None, None, "May'26", None, None, "YTD FY 26-27", None],
    [" ", " ", "Budget for \nApr 26", "Actuals for \nApr 26", "Variance", "Budget for \nMay 26", "Actuals for \nMay 26", "Variance", "Budget", "Actuals"],
    ["   ▶   REVENUE", " "],
    ["NA", "Revenue from management fees", 6200, 6300, 100, 7200, 7450, 250, 13400, 13750],
    ["Sub total", "Total revenue", 6200, 6300, 100, 7200, 7450, 250, 13400, 13750],
    ["   ▶   COSTS", " "],
    ["40001", "Courier", 10, 9, 1, 10, 9, 1, 20, 18],
    ["40012", "Depreciation", 5, 5, 0, 5, 5, 0, 10, 10],
    ["40017", "IT hardware", 3, 0, 3, 3, 0, 3, 6, 0],
    ["NA", "Back office charge", 200, 250, -50, 200, 400, -200, 400, 650],
    ["NA", "Expert network", 40, 50, -10, 40, 50, -10, 80, 100],
    ["Sub total", "   ▶   Overheads", 258, 314, 0, 258, 464, 0, 516, 778],
    [None, "Domestic trips", 60, 50, 10, 60, 50, 10, 120, 100],
    ["Sub total", "Travelling and Conveyance", 60, 50, 10, 60, 50, 10, 120, 100],
    ["70000", "Recruitment", 90, 0, 90, 0, 0, 0, 90, 0],
    ["Sub totals", "Recruitment", 90, 0, 90, 0, 0, 0, 90, 0],
    ["   ▶   P&L SUMMARY", " "],
    [None, "Total Cost", 408, 0, 0, 318, 0, 0, 726, 0],
    [None, "Tax expense", 80, 0, 0, 80, 0, 0, 160, 0],
    [None, "Current tax", 100, 0, 0, 100, 0, 0, 200, 0],
    [None, "Deferred tax", -20, 0, 0, -20, 0, 0, -40, 0],
]


def book(report=REPORT):
    wb = load_workbook(io.BytesIO(tally_workbook()))
    ws = wb.create_sheet("Detailed P&L")
    for r in report:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def changed(name, col, value):
    return [[value if (i == col and len(r) > 1 and r[1] == name) else v for i, v in enumerate(r)] for r in REPORT]


# -- reading the budget ----------------------------------------------------------------------------------------------

def test_the_budget_columns_are_read_from_the_report_sheet_not_the_trial_balance():
    rows = {r["line"]: r for r in parse_budget_workbook(book())}
    assert "Consulting Revenue" not in rows and rows["Revenue from management fees"]["amounts"] == {"Apr-26": D(6200), "May-26": D(7200)}
    assert rows["Courier"]["codes"] == ["40001"] and rows["Domestic trips"]["heading"] == "Travelling and Conveyance"
    assert rows["Recruitment"]["amounts"]["Apr-26"] == D(90)                       # "Sub totals" is not added again


def test_the_tax_budget_is_read_once_and_a_credit_keeps_its_sign():
    rows = {r["line"]: r["amounts"]["Apr-26"] for r in parse_budget_workbook(book())}
    assert rows["Current tax"] == D(100) and rows["Deferred tax"] == D(-20)
    assert "Tax expense" not in rows and "Total Cost" not in rows


def test_the_budget_column_is_found_when_the_actuals_come_first():
    swapped = [[*r[:2], r[3], r[2], r[4], r[6], r[5], *r[7:]] if len(r) > 6 else r for r in REPORT]
    swapped[2] = REPORT[2]
    rows = {r["line"]: r["amounts"] for r in parse_budget_workbook(book(swapped))}
    assert rows["Revenue from management fees"] == {"Apr-26": D(6200), "May-26": D(7200)}


# -- matching --------------------------------------------------------------------------------------------------------

NAMES = ["Consulting Revenue", "40000-Communication", "40010-Miscellaneous", "40012-Depreciation", "50000-Travel and Conveyance", "Income Tax", "Deferred Tax"]
SAVED = {"40002 internet": {"section": "expense", "group": "Technology", "line": "40000-Communication"}, "40001 courier charges": {"section": "expense", "group": "Admin", "line": "40000-Communication"},
         "40011 bank charges": {"section": "expense", "group": "Admin", "line": "40010-Miscellaneous"}, "40012 depreciation": {"section": "expense", "group": "Depreciation", "line": "40012-Depreciation"},
         "60001 d meeting": {"section": "expense", "group": "Admin", "line": "a line this report does not have"}}


def test_budget_rows_are_matched_by_code_heading_and_group():
    lines = [{"line": "Consulting Revenue", "section": "income", "group": "Revenue"}]
    rows = parse_budget_workbook(book()) + [{"line": "Service income", "codes": [], "heading": ""}, {"line": "Meeting", "codes": ["60001D"], "heading": ""}]
    got = {p["budget_line"]: (p["match"], p["method"]) for p in budget_match.propose(rows, NAMES, SAVED, lines)}
    assert got["Courier"] == ("40000-Communication", "code")
    assert got["IT hardware"] == ("40010-Miscellaneous", "code")                    # a code never used yet follows its neighbours, not depreciation's own line
    assert got["Domestic trips"] == ("50000-Travel and Conveyance", "heading")
    assert got["Current tax"][0] == "Income Tax" and got["Deferred tax"] == ("Deferred Tax", "normalized")
    assert got["Service income"] == ("Consulting Revenue", "group")
    assert got["Meeting"][0] is None


@pytest.mark.parametrize("text,code", [("60001-D Meeting", ("60001", "D")), ("60001 I", ("60001", "I")), ("40006 mobile", ("40006", "")), (40001.0, ("40001", "")), ("NA", None)])
def test_account_codes_are_split_from_their_letter(text, code):
    assert budget_match.split_code(text) == code


# -- full income -----------------------------------------------------------------------------------------------------

def propose(content):
    tb = tally_tb.parse(content, "x.xlsx")
    return full_income.propose(content, tb["periods"], tb["sheets"])


def test_income_booked_net_is_proposed_in_full_when_every_month_agrees():
    p = propose(book())
    assert p["ledger"] == "Consulting Revenue" and set(p["mapping"]) == {"Back office charge", "Expert network"}
    assert [(t["period"], t["net"], t["deducted"], t["full"]) for t in p["totals"]] == [("Apr-26", D(6000), D(300), D(6300)), ("May-26", D(7000), D(450), D(7450))]
    for m in ("Apr-26", "May-26"):
        legs = [e for e in p["entries"] if e["period"] == m]
        assert sum(D(e.get("debit", 0)) for e in legs) == sum(D(e.get("credit", 0)) for e in legs)


def test_nothing_is_proposed_when_one_month_does_not_agree_or_there_is_no_such_sheet():
    assert propose(book(changed("Back office charge", 6, 390))) is None
    assert propose(tally_workbook()) is None


def test_full_income_and_the_budget_reach_the_report_and_profit_does_not_move(team):
    c = team["preparer"]
    parsed = upload(c, book()).json()
    plain = c.post("/api/insights/tb/build-multi", json=multi_body(parsed)).json()
    body = multi_body(parsed, adjustments=parsed["full_income"]["entries"])
    body["mapping"].update(parsed["full_income"]["mapping"])
    full = c.post("/api/insights/tb/build-multi", json=body).json()
    assert [D(p["income"]) for p in full["periods"]] == [D(6300), D(7450)] and all(p["balanced"] for p in full["periods"])
    assert [p["profit"] for p in full["periods"]] == [p["profit"] for p in plain["periods"]]
    data = c.get("/api/insights/workspace").json()["data"]
    r = c.post("/api/insights/budget/upload", data={"actual_names": json.dumps([ln["line"] for ln in data["lines"]])}, files={"file": ("b.xlsx", io.BytesIO(book()))}).json()
    confirmed = {p["budget_line"]: p["match"] for p in r["proposals"] if p["match"]}
    assert confirmed["Revenue from management fees"] == "Consulting Revenue" and confirmed["Back office charge"] == "Back office charge"
    out = c.post("/api/insights/budget/apply-monthly", json={"data": data, "rows": r["rows"], "confirmed": confirmed}).json()
    assert out["months_filled"] == ["Apr-26", "May-26"]
    assert next(ln for ln in out["data"]["lines"] if ln["line"] == "Consulting Revenue")["months"]["May-26"]["budget"] in ("7200", 7200)

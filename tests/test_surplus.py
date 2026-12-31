"""Surplus: read from the accountant's sheet, worked out from the report's own profit, saved and exported."""

import io
from decimal import Decimal as D

import pytest
from openpyxl import Workbook, load_workbook

from yoraito_reporting import surplus

from test_insights_api import client, env, team  # noqa: F401  (pytest fixtures)
from test_tally_pack import multi_body, tally_workbook, upload
from xl_eval import Book

SHEET = [
    ["Acme"], ["Surplus calculation - Provisional - FY2026-27"], [], ["A", "Calculation of surplus available for distributable profits"], ["Particulars", "Amount", "Amount"],
    ["Profit after tax", None, 1000], ["Less: Committed fixed amount not debited to P&L"], ["Gross amount", "=-600*0"], ["Tax impact @ 30%", 0, 0],
    ["Adjusted profit after fixed committed amount", None, 0], [], ["Adjustments for arriving at surplus:"], ["Less: Cash outflows not reflected in P&L"],
    ["- Rent deposit paid", -300], ["- Gratuity fund balance (net of provision) ", 20, -280], ["Add: Cash inflows not reflected in P&L"], ["- Tax refund received", 80, 80],
    ["Add: Non-cash items reflected in P&L"], ["- Depreciation", 50], ["- Deferred tax", -10, 40], ["Surplus available for distributable profits", None, 840],
]


def book(rows=SHEET, name="Surplus", base=None):
    wb = load_workbook(io.BytesIO(base)) if base else Workbook()
    ws = wb.create_sheet(name)
    for r in rows:
        ws.append([0 if base is None and isinstance(v, str) and v.startswith("=") else v for v in r])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def data(**extra):
    line = lambda name, section, group, a, b: {"line": name, "section": section, "group": group, "months": {"Apr-26": {"actual": a}, "May-26": {"actual": b}}}  # noqa: E731
    return {"months": ["Apr-26", "May-26"], "lines": [line("Fees", "income", "Revenue", 1000, 1200), line("Rent", "expense", "Admin", 500, 590), line("Depreciation", "expense", "Depreciation", 20, 30),
                                                       line("Deferred tax", "expense", "Tax", -4, -6), line("Current tax", "expense", "Tax", 30, 40)], **extra}


def test_the_sheet_is_read_with_its_signs_and_its_own_total():
    r = surplus.read(book())
    assert r["sheet"] == "Surplus" and (r["stated_profit"], r["stated_total"]) == (1000, 840) and r["notes"] == []
    got = {x["name"]: (x["kind"], x["amount"]) for x in r["lines"]}
    assert got["Rent deposit paid"] == ("outflow", -300) and got["Gratuity fund balance (net of provision)"] == ("outflow", 20)      # not the block's subtotal beside it
    assert got["Tax refund received"] == ("inflow", 80) and got["Deferred tax"] == ("noncash", -10) and got["Gross amount"][0] == "commitment"
    assert not any("Adjusted" in n or "Adjustments" in n for n in got)


def test_a_sheet_that_does_not_add_up_says_so():
    rows = [r if not str(r[0] if r else "").startswith("Surplus available") else [r[0], None, 900] for r in SHEET]
    assert any("do not add up" in n for n in surplus.read(book(rows))["notes"])


@pytest.mark.parametrize("content", [b"not excel", book(name="Notes"), book([["Budget surplus ideas"], ["Something", 5]])])
def test_a_file_without_a_surplus_statement_gives_nothing(content):
    assert surplus.read(content) is None


def test_an_amount_multiplied_by_zero_is_pointed_out():
    values = [tuple(0 if isinstance(v, str) and v.startswith("=") else v for v in r) for r in SHEET]
    notes = surplus._read_rows(values, [tuple(r) for r in SHEET])["notes"]
    assert len(notes) == 1 and "Gross amount" in notes[0]
    assert not surplus._TIMES_ZERO.search("=B2*0.35") and not surplus._TIMES_ZERO.search("=B2*05")


def test_profit_depreciation_and_deferred_tax_come_from_the_report_not_the_sheet():
    s = surplus.statement(data(surplus={"May-26": surplus.read(book())}), "May-26")
    assert s["profit"] == 1000 and s["total"] == 1000 - 280 + 80 + 40 == s["stated_total"] and s["agrees"] and s["entered"]
    assert {x["name"]: x["source"] for sec in s["sections"] for x in sec["lines"]}["Depreciation"] == "report"
    wrong = [{**x, "amount": 999} if x["name"] == "Depreciation" else x for x in surplus.read(book())["lines"]]
    assert surplus.statement(data(surplus={"May-26": {"lines": wrong}}), "May-26")["total"] == s["total"]


def test_a_total_that_differs_from_the_sheet_is_shown():
    rec = {**surplus.read(book()), "stated_total": 5840}
    s = surplus.statement(data(surplus={"May-26": rec}), "May-26")
    assert s["difference"] == -5000 and s["agrees"] is False


def test_without_figures_it_is_not_called_the_surplus():
    s = surplus.statement(data(), "May-26")
    assert s["entered"] is False and s["total"] == 1040 and s["profit"] == 1000
    assert surplus.statement({"lines": [{"line": "Fees", "section": "income", "actual": 5}]}, "May-26") is None


def test_only_the_financial_year_counts_and_missing_months_are_named():
    assert surplus.year_months(["Jan-26", "Mar-26", "Apr-26", "Jun-26"], "Jun-26", 4) == (["Apr-26", "Jun-26"], ["May-26"])
    assert surplus.year_months(["Dec-26", "Jan-27"], "Jan-27", 4)[0] == ["Dec-26", "Jan-27"]
    assert surplus.year_months(["Dec-26", "Jan-27"], "Jan-27", 1) == (["Jan-27"], [])
    d = data(surplus={"May-26": {"lines": [], "fy_start": 3}})
    assert any("Mar-26" in n for n in surplus.statement(d, "May-26")["notes"])


@pytest.mark.parametrize("bad", [{"lines": "x"}, {"lines": [{"kind": "gift", "name": "a", "amount": 1}]}, {"lines": [{"kind": "inflow", "name": " ", "amount": 1}]},
                                 {"lines": [{"kind": "inflow", "name": "a", "amount": "lots"}]}, {"lines": [], "fy_start": 13}])
def test_bad_records_are_refused(bad):
    with pytest.raises(ValueError):
        surplus.clean(bad)


def build(c):
    raw = book(base=tally_workbook())
    wb = load_workbook(io.BytesIO(raw))                                      # openpyxl has no cached value for the formula, as Excel would
    next(r for r in wb["Surplus"].iter_rows() if r[0].value == "Gross amount")[1].value = 0
    buf = io.BytesIO()
    wb.save(buf)
    p = upload(c, buf.getvalue()).json()
    r = c.post("/api/insights/tb/build-multi", json=multi_body(p, surplus=p["surplus"]))
    assert r.status_code == 201
    return buf.getvalue(), c.get("/api/insights/workspace").json()


def test_building_from_the_workbook_keeps_its_surplus_for_the_last_month_and_exports_it(team):
    c = team["preparer"]
    _, ws = build(c)
    assert list(ws["data"]["surplus"]) == ["May-26"]
    s = c.post("/api/insights/analyze", json={**ws["data"], "period_months": ["May-26"]}).json()["surplus"]
    assert s["entered"] and s["sheet"] == "Surplus"
    assert c.post("/api/insights/analyze", json={**ws["data"], "period_months": ["Apr-26"]}).json()["surplus"]["entered"] is False
    pack = c.post("/api/insights/report/mis-pack", json={}).content
    wb = load_workbook(io.BytesIO(pack))
    row = next(r[0].row for r in wb["Surplus"].iter_rows() if r[0].value == "Surplus available")
    assert abs(D(str(Book(wb).number("Surplus", "C", row))) - D(s["total"])) < D("0.01")


def test_changing_the_surplus_after_approval_asks_for_review_again(team):
    from yoraito_reporting.web import insights
    d = data(period_months=["May-26"])
    before = insights._fingerprint(d)
    assert insights._fingerprint({**d, "surplus": {"Apr-26": {"lines": []}}}) == before
    assert insights._fingerprint({**d, "surplus": {"May-26": {"lines": [{"kind": "inflow", "name": "a", "amount": 1}]}}}) != before


def test_the_page_upload_reads_the_sheet_and_explains_a_wrong_or_locked_file(team):
    send = lambda content, url: team["preparer"].post(url, files={"file": ("a.xlsx", io.BytesIO(content))})  # noqa: E731
    assert send(book(), "/api/insights/surplus/upload").json()["stated_total"] == "840.00"
    assert "No surplus sheet" in send(book(name="Notes"), "/api/insights/surplus/upload").json()["detail"]
    locked = bytes.fromhex("d0cf11e0a1b11ae1") + b"\0" * 600
    for url in ("/api/insights/surplus/upload", "/api/insights/budget/upload", "/api/insights/tb/parse"):
        r = send(locked, url)
        assert r.status_code == 422 and "password" in r.json()["detail"]


BS = [["Acme"], ["PARTICULARS ", "Mar 26", "Apr 26", "May 26", "Jun 26"], ["Share of profits paid", 0, 0, -70, None], ["Provision for Gratuity", 80, 85, 90, None], ["Acme Gratuity Fund", -75, -76, -78, None],
      ["Gross block", 1000, 1100, 1250, None], ["Rent deposits", 200, 300, 300, None], ["GST Input tax credit", 500, 420, 440, None]]
CFS = [["Ref", "Particulars", "Apr 26", "May 26", "YTD"], [None, "Proceeds from GST refund", 90, 0, 90]]


def statements(bs=BS, cfs=CFS, base=None):
    raw = book(bs, "Summary BS", base)
    return book(cfs, "CFS", raw) if cfs else raw


def amounts(r):
    return {x["name"]: (x["kind"], x["amount"]) for x in r["lines"]}


def test_without_a_surplus_sheet_it_is_worked_out_from_the_balance_sheet():
    r = surplus.read(statements())
    assert (r["sheet"], r["period"]) == ("Summary BS", "May-26") and "stated_total" not in r                      # June has a heading but no figures
    assert amounts(r) == {"Rent deposit paid": ("outflow", -100), "Capital expenditure": ("outflow", -250), "GST Input Tax Credit (ITC)": ("outflow", -30),
                          "GST ITC refund received": ("inflow", 90), "Gratuity fund balance (net of provision)": ("outflow", 12)}
    assert len(r["notes"]) == 1 and "Provisional" in r["notes"][0] and "70.00" in r["notes"][0]
    s = surplus.statement(data(surplus={"May-26": r}), "May-26")
    assert s["entered"] and s["total"] == 1040 - 100 - 250 - 30 + 90 + 12 and s.get("stated_total") is None


def test_the_refund_only_splits_the_gst_line_and_the_accountants_sheet_wins():
    total = lambda r: sum(x["amount"] for x in r["lines"])  # noqa: E731
    assert total(surplus.read(statements(cfs=None))) == total(surplus.read(statements()))
    assert surplus.read(book(base=statements()))["sheet"] == "Surplus"


def test_a_returned_deposit_is_money_in_and_a_missing_row_is_named():
    rows = [["Rent deposits", 200, 200, 150, None] if r[0] == "Rent deposits" else r for r in BS if r[0] != "GST Input tax credit"]
    r = surplus.read(statements(rows))
    assert amounts(r)["Rent deposit returned"] == ("inflow", 50) and any("GST input tax credit" in n for n in r["notes"])


@pytest.mark.parametrize("rows", [[r[:1] + r[2:] for r in BS[1:]], [r for r in BS if r[0] != "Gross block"]])
def test_no_opening_balance_or_no_fixed_assets_means_no_surplus(rows):
    assert surplus.read(statements(rows)) is None


def test_january_to_march_still_starts_from_the_march_before():
    rows = [["PARTICULARS", "Mar 26", "Dec 26", "Jan 27"], ["Gross block", 1000, 1100, 1300]]
    r = surplus.from_balance_sheet([tuple(x) for x in rows])
    assert r["period"] == "Jan-27" and amounts(r)["Capital expenditure"] == ("outflow", -300)


@pytest.mark.parametrize("period, kept", [("May-26", ["May-26"]), ("Jul-26", [])])
def test_building_saves_the_worked_out_surplus_only_for_its_own_month(team, period, kept):
    c = team["preparer"]
    p = upload(c, statements(base=tally_workbook())).json()
    assert p["surplus"]["period"] == "May-26"
    assert c.post("/api/insights/tb/build-multi", json=multi_body(p, surplus={**p["surplus"], "period": period})).status_code == 201
    assert list(c.get("/api/insights/workspace").json()["data"].get("surplus") or {}) == kept

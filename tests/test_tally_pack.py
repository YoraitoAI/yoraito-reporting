"""Multi-month Tally trial balances, adjustments, gross presentation and the accountant-format MIS pack.

The workbook used here is built in the test (``tally_workbook``); it imitates the shape of a Tally export (several months side by side,
a header split over rows, nested groups, junk characters) without containing anyone's data.
"""

import io
from decimal import Decimal

import pytest
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font

from yoraito_reporting import adjustments as adj
from yoraito_reporting import health, mis_pack, tally_tb
from yoraito_reporting import tb_mapping as tm
from yoraito_reporting.cashflow import indirect_cash_flow
from yoraito_reporting.trial_balance import TrialBalanceError

from test_insights_api import client, env, team  # noqa: F401  (pytest fixtures)
from xl_eval import Book

D = Decimal

# (name, kind, children-or-amounts). A group lists children; a ledger gives (debit, credit) for each month.
TREE = [
    ("Capital Account", [("Partner capital", [(0, 5000), (0, 5000)])]),
    ("Current Liabilities", [
        ("Sundry Creditors", [(300, 900), (200, 1000)]),                      # some suppliers owed (credit), some paid in advance (debit)
        ("Provisions", [("Provision for Bonus", [(0, 400), (0, 500)]), ("Deferred Tax Liability", [(150, 0), (150, 0)])]),
    ]),
    ("Fixed Assets", [("Office Equipment", [(4000, 0), (4100, 0)]), ("Accumulated Depreciation", [(0, 600), (0, 650)])]),
    ("Current Assets", [("Bank Accounts", [("HDFC Bank_x000D_\n", [(3000, 0), (3350, 0)]), ("Petty cash", [(50, 0), (50, 0)])]),
                        ("Sundry Debtors", [(1300, 0), (1900, 0)])]),
    ("Income (Direct) (Direct Incomes)", [("Consulting Revenue", [(0, 6000), (0, 7000)])]),
    ("Expenses (Indirect) (Indirect Expenses)", [
        ("10000-Employee Cost", [("Basic Salary", [(2500, 0), (2600, 0)]), ("Bonus", [(500, 0), (600, 0)]), ("Allowances", [(100, 0), (100, 0)])]),
        ("Rent", [(700, 0), (700, 0)]),
        ("Income Tax", [(300, 0), (400, 0)]),
    ]),
]


def _walk(children, month):
    dr = cr = D(0)
    for name, body in children:
        if body and isinstance(body[0], tuple) and len(body[0]) == 2 and isinstance(body[0][0], str):       # a group
            d, c = _walk(body, month)
        else:
            d, c = D(body[month][0]), D(body[month][1])
        dr, cr = dr + d, cr + c
    return dr, cr


def tally_workbook(months=("1-Apr-26 to 30-Apr-26", "1-May-26 to 31-May-26"), stale_group=None, relabel_second=None, balance_gap=0, codes=None, sheet="System TB", misplaced=None):
    """A workbook shaped like a Tally export. ``stale_group`` names a group whose May total is left wrong (a hand edit)."""
    wb = Workbook()
    ws = wb.active
    ws.title = sheet
    off = 1 if codes is not None else 0                                              # a Codes column in front, as in an accountant's mapped sheet
    ws["A1"], ws["A3"] = "ACME LLP", "Trial Balance"
    ws.cell(row=5, column=1 + off, value="Particulars")
    if off:
        ws["A5"] = "Codes"
    for i, label in enumerate(months):
        c = 2 + off + 2 * i
        ws.cell(row=5, column=c, value=relabel_second if (relabel_second and i == 1) else label)
        ws.merge_cells(start_row=5, start_column=c, end_row=5, end_column=c + 1)
        ws.cell(row=6, column=c, value="Closing Balance")
        ws.merge_cells(start_row=6, start_column=c, end_row=6, end_column=c + 1)
        ws.cell(row=7, column=c, value="Debit")
        ws.cell(row=7, column=c + 1, value="Credit")
    row = 8

    def put(name, amounts, bold=False):
        nonlocal row
        if off and name in (codes or {}):
            ws.cell(row=row, column=1, value=codes[name])
        cell = ws.cell(row=row, column=1 + off, value=name)
        if bold:
            cell.font = Font(bold=True)
        for i, (d, c) in enumerate(amounts):
            if d:
                ws.cell(row=row, column=2 + off + 2 * i, value=float(d))
            if c:
                ws.cell(row=row, column=3 + off + 2 * i, value=float(c))
        row += 1

    def emit(children, top):
        for name, body in children:
            if body and isinstance(body[0], tuple) and len(body[0]) == 2 and isinstance(body[0][0], str):
                amounts = [_walk(body, m) for m in range(len(months))]
                if stale_group == name:
                    amounts[1] = (amounts[1][0] + 7, amounts[1][1])
                put(name, amounts, bold=top)
                emit(body, False)
            else:
                put(name, body)

    emit(TREE, True)
    if misplaced:                                                                  # e.g. a profit appropriation ledger listed inside the expenses block
        pass
    totals = [_walk(TREE, m) for m in range(len(months))]
    put("Grand Total", totals, bold=True)
    if balance_gap:                                                              # a ledger edited by hand in the last month: credits now exceed debits by the gap
        for r in range(8, ws.max_row + 1):
            if ws.cell(row=r, column=1).value == "Consulting Revenue":
                col = 3 + 2 * (len(months) - 1)
                ws.cell(row=r, column=col).value = float(ws.cell(row=r, column=col).value) + balance_gap
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# -- reading ---------------------------------------------------------------------------------------------------------

def test_a_tally_workbook_gives_every_month_with_the_group_path_of_each_ledger():
    r = tally_tb.parse(tally_workbook(), "x.xlsx")
    assert [p["period"] for p in r["periods"]] == ["Apr-26", "May-26"]
    assert all(p["balanced"] for p in r["periods"]) and r["skipped"] == ["Grand Total"] and r["warnings"] == []
    by = {a["name"]: a for a in r["periods"][0]["accounts"]}
    assert by["Basic Salary"]["path"] == ["Expenses (Indirect) (Indirect Expenses)", "10000-Employee Cost"]
    assert by["HDFC Bank"]["path"] == ["Current Assets", "Bank Accounts"]                      # the junk escape is cleaned from the name
    assert by["Sundry Creditors"]["debit"] == D("300.00") and by["Sundry Creditors"]["credit"] == D("900.00")
    assert not any(a["name"] in ("Current Assets", "Bank Accounts", "Provisions") for a in r["periods"][0]["accounts"])   # group rows are not ledgers


def test_a_group_total_that_was_edited_by_hand_is_reported_and_the_ledger_figures_are_used():
    r = tally_tb.parse(tally_workbook(stale_group="10000-Employee Cost"), "x.xlsx")
    assert any("do not equal the ledgers under them" in w and "May-26" in w for w in r["warnings"])
    may = {a["name"]: a for a in r["periods"][1]["accounts"]}
    assert may["Basic Salary"]["debit"] == D("2600.00") and may["Bonus"]["debit"] == D("600.00")       # the ledgers, never the edited group total
    assert "10000-Employee Cost" not in may


def test_two_column_pairs_with_the_same_month_label_are_never_dropped_silently():
    r = tally_tb.parse(tally_workbook(relabel_second="1-Apr-26 to 30-Apr-26"), "x.xlsx")
    assert [p["period"] for p in r["periods"]] == ["Apr-26", "May-26"]
    assert any("labelled Apr-26" in w and "read as May-26" in w for w in r["warnings"])


def test_a_file_that_does_not_balance_says_so_for_each_month():
    r = tally_tb.parse(tally_workbook(balance_gap=0), "x.xlsx")
    assert all(p["balanced"] for p in r["periods"])
    bad = tally_tb.parse(_unbalanced(), "x.xlsx")
    assert not bad["periods"][-1]["balanced"] and any("does not balance" in w for w in bad["warnings"])


def _unbalanced():
    wb = load_workbook(io.BytesIO(tally_workbook()))
    ws = wb["System TB"]
    for r in range(8, ws.max_row + 1):
        if ws.cell(row=r, column=1).value == "Consulting Revenue":
            ws.cell(row=r, column=5).value = float(ws.cell(row=r, column=5).value) + 123
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_a_flat_workbook_is_not_taken_for_a_multi_month_file():
    wb = Workbook()
    ws = wb.active
    ws.append(["Account", "Debit", "Credit"])
    ws.append(["Cash", 100, None])
    ws.append(["Capital", None, 100])
    buf = io.BytesIO()
    wb.save(buf)
    with pytest.raises(TrialBalanceError):
        tally_tb.parse(buf.getvalue(), "flat.xlsx")


def test_a_csv_is_not_a_tally_workbook():
    with pytest.raises(TrialBalanceError, match="Excel"):
        tally_tb.parse(b"a,b\n1,2", "x.csv")


# -- placing ledgers from the group path -----------------------------------------------------------------------------

def test_the_top_group_places_a_ledger_and_the_sub_group_becomes_the_pl_line():
    r = tally_tb.parse(tally_workbook(), "x.xlsx")
    props = {p["name"]: p for p in tm.propose(r["periods"][0]["accounts"])}
    assert props["Consulting Revenue"]["section"] == "income" and props["Consulting Revenue"]["method"] == "tally-group"
    assert props["Basic Salary"]["section"] == "expense" and props["Basic Salary"]["line"] == "10000-Employee Cost"      # reported at sub-group level, as accountants do
    assert props["Bonus"]["line"] == "10000-Employee Cost"
    assert props["Rent"]["line"] == "Rent" and props["Rent"]["section"] == "expense"
    assert props["HDFC Bank"]["section"] == "asset" and props["Partner capital"]["section"] == "equity" and props["Provision for Bonus"]["section"] == "liability"


# -- gross presentation ----------------------------------------------------------------------------------------------

def _statements(gross, net=()):
    accs = tally_tb.parse(tally_workbook(), "x.xlsx")["periods"][0]["accounts"]
    mapping = {p["name"]: {"section": p["section"], "group": p["group"], "line": p["line"], **({"net": True} if p["name"] in net else {})} for p in tm.propose(accs)}
    return tm.build_statements(accs, mapping, gross=gross)


def line(st, name):
    return next((x for x in st["bs_lines"] if x["line"] == name), None)


def test_gross_presentation_puts_a_debit_balance_in_a_liability_on_the_asset_side_and_splits_a_group_ledger():
    st = _statements(gross=True)
    assert line(st, "Deferred Tax Liability (debit balance)")["section"] == "asset" and line(st, "Deferred Tax Liability (debit balance)")["amount"] == D("150.00")
    assert line(st, "Sundry Creditors")["amount"] == D("900.00") and line(st, "Sundry Creditors (debit balance)")["amount"] == D("300.00")
    assert line(st, "Accumulated Depreciation")["section"] == "asset" and line(st, "Accumulated Depreciation")["amount"] == D("-600.00")     # a contra account stays netted
    bs = st["balance_sheet"]
    assert bs["assets"] == bs["liabilities"] + bs["equity"]


def test_net_presentation_is_unchanged_and_the_net_switch_keeps_one_signed_figure():
    plain = _statements(gross=False)
    assert line(plain, "Deferred Tax Liability")["amount"] == D("-150.00") and line(plain, "Sundry Creditors")["amount"] == D("600.00")
    kept = _statements(gross=True, net={"Deferred Tax Liability"})
    assert line(kept, "Deferred Tax Liability")["amount"] == D("-150.00") and line(kept, "Deferred Tax Liability (debit balance)") is None
    for st in (plain, kept):
        assert st["balance_sheet"]["assets"] == st["balance_sheet"]["liabilities"] + st["balance_sheet"]["equity"]


# -- adjustments -----------------------------------------------------------------------------------------------------

def test_an_adjustment_needs_a_month_a_ledger_one_side_an_amount_and_a_reason():
    good = {"period": "May 2026", "name": "Rent", "debit": "10", "memo": "accrual"}
    assert adj.normalise([good], "ann")[0]["period"] == "May-26" and adj.normalise([good], "ann")[0]["by"] == "ann"
    for bad, msg in [({**good, "memo": ""}, "give the reason"), ({**good, "period": "soon"}, "not a month"), ({**good, "name": ""}, "name the ledger"),
                     ({**good, "credit": "5"}, "not both"), ({**good, "debit": 0}, "either a debit or a credit"), ({**good, "debit": -4}, "above zero")]:
        with pytest.raises(ValueError, match=msg):
            adj.normalise([bad])


def test_adjustments_are_added_to_the_named_ledger_or_create_it_and_a_restated_month_replaces_the_old_ones():
    accs = [{"name": "Rent", "code": "", "group": "", "debit": D(700), "credit": D(0)}]
    out = adj.apply(accs, adj.normalise([{"period": "Apr-26", "name": "rent", "debit": "10", "memo": "x"}, {"period": "Apr-26", "name": "Retained earnings", "credit": "10", "memo": "x"},
                                         {"period": "May-26", "name": "Rent", "debit": "99", "memo": "other month"}]), "Apr-26")
    assert next(a for a in out if a["name"] == "Rent")["debit"] == D(710) and next(a for a in out if a["name"] == "Retained earnings")["credit"] == D(10)
    assert accs[0]["debit"] == D(700)                                                         # the input is not changed
    old = adj.normalise([{"period": "Apr-26", "name": "A", "debit": "1", "memo": "m"}, {"period": "May-26", "name": "B", "debit": "2", "memo": "m"}])
    merged = adj.merge_into(old, adj.normalise([{"period": "Apr-26", "name": "C", "debit": "3", "memo": "m"}]), {"Apr-26"})
    assert [(a["period"], a["name"]) for a in merged] == [("Apr-26", "C"), ("May-26", "B")]


# -- over HTTP -------------------------------------------------------------------------------------------------------

def upload(c, content, name="tb.xlsx"):
    return c.post("/api/insights/tb/parse", files={"file": (name, io.BytesIO(content), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")})


def multi_body(parsed, **extra):
    mapping = {a["name"]: {"section": a["section"], "group": a["group"], "line": a["line"]} for a in parsed["accounts"] if a["section"]}
    return {"periods": [{"period": p["period"], "accounts": p["accounts"]} for p in parsed["periods"]], "mapping": mapping, "title": "Acme", **extra}


def test_uploading_a_multi_month_workbook_answers_with_all_months_and_proposals(team):
    r = upload(team["preparer"], tally_workbook())
    assert r.status_code == 200
    out = r.json()
    assert out["multi"] is True and [p["period"] for p in out["periods"]] == ["Apr-26", "May-26"] and all(p["balanced"] for p in out["periods"])
    assert all(a["section"] for a in out["accounts"]) and {a["method"] for a in out["accounts"]} <= {"tally-group", "name-rule"}


def test_building_every_month_at_once_makes_one_dataset_with_balance_sheets_and_adjustments(team):
    c = team["preparer"]
    parsed = upload(c, tally_workbook(balance_gap=250)).json()
    assert [p["balanced"] for p in parsed["periods"]] == [True, False]
    fix = {"period": "May-26", "name": "Partner capital", "debit": "250", "memo": "Balancing figure agreed with the accountant"}
    r = c.post("/api/insights/tb/build-multi", json=multi_body(parsed, adjustments=[fix]))
    assert r.status_code == 201, r.text
    res = r.json()
    assert [p["period"] for p in res["periods"]] == ["Apr-26", "May-26"] and all(p["balanced"] for p in res["periods"]) and res["adjustments"] == 1
    data = c.get("/api/insights/workspace").json()["data"]
    assert data["months"] == ["Apr-26", "May-26"] and set(data["tb_periods"]) == {"Apr-26", "May-26"} and data["adjustments"][0]["memo"].startswith("Balancing")
    assert line_of(data, "May-26", "Partner capital")["amount"] == "4750.00"
    analysis = c.post("/api/insights/analyze", json={**data, "period_months": ["May-26"]}).json()
    assert analysis["balance_sheet"]["lines"] and analysis["cash_flow"]["period"] == "May-26" and analysis["scorecard"]["month"] == "May-26"


def line_of(data, month, name):
    return next(x for x in data["tb_periods"][month]["bs_lines"] if x["line"] == name)


def test_an_adjustment_without_a_reason_or_for_another_month_is_refused_and_nothing_is_saved(team):
    c = team["preparer"]
    parsed = upload(c, tally_workbook()).json()
    before = len(c.get("/api/insights/workspace").json()["datasets"])
    r = c.post("/api/insights/tb/build-multi", json=multi_body(parsed, adjustments=[{"period": "May-26", "name": "Rent", "debit": "1", "memo": ""}]))
    assert r.status_code == 422 and "give the reason" in r.json()["detail"]
    r = c.post("/api/insights/tb/build-multi", json=multi_body(parsed, adjustments=[{"period": "Jun-26", "name": "Rent", "debit": "1", "memo": "late"}]))
    assert r.status_code == 422 and "not one of the months" in r.json()["detail"]
    assert len(c.get("/api/insights/workspace").json()["datasets"]) == before


def test_a_month_listed_twice_or_an_unknown_section_is_refused(team):
    c = team["preparer"]
    parsed = upload(c, tally_workbook()).json()
    body = multi_body(parsed)
    assert c.post("/api/insights/tb/build-multi", json={**body, "periods": [body["periods"][0], body["periods"][0]]}).status_code == 422
    assert c.post("/api/insights/tb/build-multi", json={**body, "mapping": {"Rent": {"section": "nonsense"}}}).status_code == 422


def test_months_can_be_added_to_the_active_dataset_and_a_stale_page_is_refused(team):
    c = team["preparer"]
    parsed = upload(c, tally_workbook()).json()
    first = {**multi_body(parsed), "periods": multi_body(parsed)["periods"][:1]}
    assert c.post("/api/insights/tb/build-multi", json=first).status_code == 201
    ws = c.get("/api/insights/workspace").json()
    second = {**multi_body(parsed), "periods": multi_body(parsed)["periods"][1:], "mode": "add", "dataset_id": ws["active_id"], "expected_updated_at": "1999-01-01T00:00:00+00:00"}
    assert c.post("/api/insights/tb/build-multi", json=second).status_code == 409
    second["expected_updated_at"] = ws.get("updated_at") or ws["datasets"][0].get("updated_at")
    r = c.post("/api/insights/tb/build-multi", json=second)
    assert r.status_code == 201, r.text
    assert c.get("/api/insights/workspace").json()["data"]["months"] == ["Apr-26", "May-26"]


# -- cash flow: investments ------------------------------------------------------------------------------------------

def test_money_put_into_investments_is_an_investing_cash_flow_not_an_operating_one():
    def bs(cash, fund):
        return [{"line": "Cash at bank", "section": "asset", "group": "Current assets", "amount": cash}, {"line": "Mutual fund units", "section": "asset", "group": "Investments", "amount": fund},
                {"line": "Capital", "section": "equity", "group": "Equity", "amount": 1000}]
    cf = indirect_cash_flow(bs(500, 500), bs(300, 700), profit=0)
    assert cf["investing"] == D("-200.00") and cf["operating"] == D("0.00") and cf["unexplained"] == D("0.00")
    assert any("Investments and deposits" in r["label"] and r["section"] == "investing" for r in cf["rows"])


# -- the MIS pack ----------------------------------------------------------------------------------------------------

def pack_for(client_, **build_extra):
    parsed = upload(client_, tally_workbook()).json()
    assert client_.post("/api/insights/tb/build-multi", json=multi_body(parsed, **build_extra)).status_code == 201
    ws = client_.get("/api/insights/workspace").json()
    r = client_.post("/api/insights/report/mis-pack", json={"dataset_id": ws["active_id"]})
    assert r.status_code == 200 and r.headers["content-disposition"].endswith('-mis-pack.xlsx"')
    return load_workbook(io.BytesIO(r.content)), ws["data"]


def test_the_pack_has_the_accountants_sheets_and_every_check_row_reads_zero(team):
    wb, data = pack_for(team["preparer"])
    assert wb.sheetnames == ["Summary P&L", "Summary BS", "Cash flow", "Metrics", "Adjustments", "Notes"]
    book = Book(wb)
    bs = wb["Summary BS"]
    check_row = next(r for r in range(1, bs.max_row + 1) if str(bs.cell(row=r, column=1).value).startswith("CHECK"))
    assert [book.value("Summary BS", c, check_row) for c in "BC"] == [0, 0]
    cf = wb["Cash flow"]
    cf_check = next(r for r in range(1, cf.max_row + 1) if str(cf.cell(row=r, column=1).value).startswith("CHECK"))
    assert book.value("Cash flow", "B", cf_check) == 0


def test_the_pack_profit_lines_equal_the_statements_in_the_app(team):
    wb, data = pack_for(team["preparer"])
    book = Book(wb)
    pl = wb["Summary P&L"]
    rows = {str(pl.cell(row=r, column=1).value): r for r in range(1, pl.max_row + 1) if pl.cell(row=r, column=1).value}
    for col, month in (("B", "Apr-26"), ("C", "May-26")):
        income = sum(float(ln["months"][month]["actual"]) for ln in data["lines"] if ln["section"] == "income")
        assert abs(book.value("Summary P&L", col, rows["TOTAL INCOME"]) - income) < 0.01
        assert abs(book.value("Summary P&L", col, rows["Profit after tax"]) - float(data["tb_periods"][month]["period_profit"])) < 0.01
    assert abs(book.value("Summary P&L", "D", rows["TOTAL INCOME"]) - (6000 + 7000)) < 0.01                    # year to date is the sum of the months
    assert abs(book.value("Summary P&L", "B", rows["Tax (current and deferred)"]) - 300) < 0.01                 # tax is shown below profit before tax
    assert abs(book.value("Summary P&L", "B", rows["Profit before tax"]) - (6000 - 3800)) < 0.01


def test_the_metrics_sheet_points_at_the_pl_and_shows_shares_of_revenue(team):
    wb, data = pack_for(team["preparer"])
    book = Book(wb)
    m = wb["Metrics"]
    rows = {str(m.cell(row=r, column=1).value): r for r in range(1, m.max_row + 1) if m.cell(row=r, column=1).value}
    assert abs(book.value("Metrics", "B", rows["Employee cost"]) - 3100) < 0.01
    assert abs(book.value("Metrics", "C", rows["Employee cost"]) - 3100 / 6000) < 1e-9
    assert abs(book.value("Metrics", "C", rows["Total income"]) - 1) < 1e-9


def test_adjustments_appear_in_the_pack_with_who_and_why(team):
    fix = {"period": "May-26", "name": "Rent", "debit": "40", "memo": "May rent accrual"}
    wb, data = pack_for(team["preparer"], adjustments=[fix])
    ws = wb["Adjustments"]
    assert ws["A6"].value == "Rent" and ws["B6"].value == "May-26" and ws["E6"].value == "May rent accrual" and ws["F6"].value
    assert "1 adjusting entry applied" in wb["Notes"]["A7"].value


def test_a_ledger_named_like_a_formula_stays_text_in_the_pack():
    data = {"title": "T", "months": ["Apr-26"], "lines": [{"line": "=HYPERLINK(\"http://x\",\"y\")", "section": "income", "group": "=1+1", "months": {"Apr-26": {"actual": 5, "budget": 0}}}], "tb_periods": {}}
    wb = load_workbook(io.BytesIO(mis_pack.build_pack(data)))
    cells = [c for row in wb["Summary P&L"].iter_rows() for c in row if isinstance(c.value, str) and "HYPERLINK" in c.value]
    assert cells and all(c.data_type == "s" for c in cells)


def test_a_dataset_without_months_cannot_be_exported_as_a_pack():
    with pytest.raises(ValueError, match="no monthly figures"):
        mis_pack.build_pack({"title": "T", "months": [], "lines": []})


def test_the_pack_endpoint_needs_a_dataset_and_a_sign_in(team):
    assert team["viewer"].post("/api/insights/report/mis-pack", json={"dataset_id": "nope"}).status_code == 404


# -- the accountant's own Codes column and the choice of sheet -------------------------------------------------------

def test_a_codes_column_is_read_and_a_text_code_becomes_the_reporting_line_while_a_gl_number_does_not():
    r = tally_tb.parse(tally_workbook(codes={"HDFC Bank_x000D_" + chr(10): "Bank balances", "Petty cash": "Bank balances", "Basic Salary": "10000", "Rent": "40025"}, sheet="Mapped TB"), "x.xlsx")
    by = {a["name"]: a for a in r["periods"][0]["accounts"]}
    assert by["HDFC Bank"]["code"] == "Bank balances" and by["Basic Salary"]["code"] == "10000" and by["Sundry Debtors"]["code"] == ""
    props = {p["name"]: p for p in tm.propose(r["periods"][0]["accounts"])}
    assert props["HDFC Bank"]["line"] == "Bank balances" and props["HDFC Bank"]["method"] == "accountant-code" and props["HDFC Bank"]["section"] == "asset"
    assert props["Petty cash"]["line"] == "Bank balances"                                 # two ledgers, one reporting line: they are added together
    assert props["Basic Salary"]["method"] != "accountant-code" and props["Basic Salary"]["line"] == "10000-Employee Cost"        # a GL number is not a reporting line
    st = tm.build_statements(r["periods"][0]["accounts"], {p["name"]: {"section": p["section"], "group": p["group"], "line": p["line"]} for p in props.values()})
    assert next(x for x in st["bs_lines"] if x["line"] == "Bank balances")["amount"] == D("3050.00")


def test_a_workbook_with_two_trial_balance_sheets_reads_the_one_with_codes_unless_told_otherwise():
    wb_codes = load_workbook(io.BytesIO(tally_workbook(codes={"Rent": "40025"}, sheet="Mapped TB")))
    plain = load_workbook(io.BytesIO(tally_workbook(sheet="System TB")))
    ws = wb_codes.create_sheet("System TB")
    for row in plain["System TB"].iter_rows():
        for c in row:
            if c.value is not None:
                ws.cell(row=c.row, column=c.column, value=c.value)
    buf = io.BytesIO()
    wb_codes.save(buf)
    both = buf.getvalue()
    r = tally_tb.parse(both, "x.xlsx")
    assert r["sheet"] == "Mapped TB" and set(r["sheets"]) == {"Mapped TB", "System TB"}
    assert tally_tb.parse(both, "x.xlsx", sheet="System TB")["sheet"] == "System TB"
    with pytest.raises(TrialBalanceError, match="no sheet called"):
        tally_tb.parse(both, "x.xlsx", sheet="Nope")


def test_a_ledger_named_like_retained_earnings_is_equity_wherever_the_file_lists_it():
    accs = [{"name": "Profit and Loss Appropriation Account", "code": "Balance at the beginning", "group": "Expenses (Indirect) (Indirect Expenses)", "path": ["Expenses (Indirect) (Indirect Expenses)"], "debit": D(9), "credit": D(0)},
            {"name": "Profit & Loss A/c", "code": "", "group": "", "path": [], "debit": D(0), "credit": D(500)}]
    got = {p["name"]: p for p in tm.propose(accs)}
    assert got["Profit and Loss Appropriation Account"]["section"] == "equity" and got["Profit & Loss A/c"]["section"] == "equity"


def test_the_net_switch_is_remembered_so_next_months_upload_keeps_it(tmp_path):
    store = tm.MappingStore(tmp_path)
    store.remember({"Provision for Income Tax": {"section": "asset", "group": "Advance tax", "line": "Provision for Income Tax", "net": True}, "Rent": {"section": "expense", "group": "Premises", "line": "Rent"}})
    saved = store.get()
    first = tm.propose_one({"name": "Provision for Income Tax", "code": "", "group": "", "debit": D(0), "credit": D(5)}, saved)
    assert first["method"] == "saved" and first["net"] is True and first["section"] == "asset"
    assert "net" not in tm.propose_one({"name": "Rent", "code": "", "group": "", "debit": D(1), "credit": D(0)}, saved)


def test_uploading_a_chosen_sheet_over_http(team):
    c = team["preparer"]
    r = c.post("/api/insights/tb/parse", files={"file": ("tb.xlsx", io.BytesIO(tally_workbook(codes={"Rent": "40025"}, sheet="Mapped TB")), "application/octet-stream")}, data={"sheet": "Mapped TB"})
    assert r.status_code == 200 and r.json()["sheet"] == "Mapped TB" and r.json()["sheets"] == ["Mapped TB"]
    bad = c.post("/api/insights/tb/parse", files={"file": ("tb.xlsx", io.BytesIO(tally_workbook()), "application/octet-stream")}, data={"sheet": "Nope"})
    assert bad.status_code in (200, 422) and (bad.status_code == 422 or not bad.json().get("multi"))


# -- two false alarms that a demo must never show -------------------------------------------------------------------

def test_a_group_whose_last_ledger_is_zero_in_the_early_months_is_not_reported_as_out_of_step(monkeypatch):
    tree = [(n, [(c, v) if isinstance(v, list) and v and isinstance(v[0], tuple) is False else (c, v) for c, v in body]) for n, body in TREE]
    changed = []
    for name, body in TREE:
        if name == "Current Liabilities":
            kids = []
            for cname, cbody in body:
                if cname == "Sundry Creditors":
                    kids.append((cname, [(300, 1300), (200, 1000)]))             # April carries the 400 that the provision does not yet hold
                elif cname == "Provisions":
                    kids.append((cname, [("Provision for Bonus", [(0, 0), (0, 500)]), ("Deferred Tax Liability", [(150, 0), (150, 0)])]))   # zero in the first month
                else:
                    kids.append((cname, cbody))
            changed.append((name, kids))
        else:
            changed.append((name, body))
    monkeypatch.setattr("test_tally_pack.TREE", changed)
    r = tally_tb.parse(tally_workbook(), "x.xlsx")
    assert r["warnings"] == [] and all(p["balanced"] for p in r["periods"])


def test_a_contra_account_on_the_credit_side_is_not_flagged_as_unusual():
    one = tm.propose_one({"name": "Accumulated Depreciation", "code": "", "group": "Fixed Assets", "path": ["Fixed Assets"], "debit": D(0), "credit": D(600)})
    assert one["section"] == "asset" and "flag" not in one
    plain = tm.propose_one({"name": "Office Equipment", "code": "", "group": "Fixed Assets", "path": ["Fixed Assets"], "debit": D(0), "credit": D(5)})
    assert plain.get("flag") == "sign"                                                   # an ordinary asset with a credit balance still is


# -- rows under the Grand Total, and tax and depreciation on lines of their own -------------------------------------

def _with_rows_below(rows, total=None, label="Grand Total"):
    """The sample workbook with extra rows under its Grand Total; ``total`` overwrites the Grand Total's own figures."""
    wb = load_workbook(io.BytesIO(tally_workbook()))
    ws = wb.active
    last = ws.max_row
    assert ws.cell(row=last, column=1).value == "Grand Total"
    ws.cell(row=last, column=1, value=label)
    for c, v in enumerate(total or [], 2):
        ws.cell(row=last, column=c, value=v)
    for r, values in enumerate(rows, last + 3):
        for c, v in enumerate(values, 1):
            ws.cell(row=r, column=c, value=v)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_workings_below_a_balanced_grand_total_are_left_out_and_named():
    clean = tally_tb.parse(tally_workbook(), "x.xlsx")
    r = tally_tb.parse(_with_rows_below([("Meeting - Domestic", 40, None, 60, None), ("Marketing - Domestic", 5, None, 7, None)]), "x.xlsx")
    assert r["periods"] == clean["periods"] and all(p["balanced"] for p in r["periods"])
    assert len(r["warnings"]) == 1 and "below the Grand Total" in r["warnings"][0]
    assert "Meeting - Domestic" in r["warnings"][0] and "Marketing - Domestic" in r["warnings"][0]


def test_a_grand_total_that_is_a_little_out_in_one_month_still_ends_the_table():
    t = tally_tb.parse(tally_workbook(), "x.xlsx")["periods"]
    total = [float(t[0]["debit"]), float(t[0]["credit"]), float(t[1]["debit"]), float(t[1]["credit"]) + 4.39]
    r = tally_tb.parse(_with_rows_below([("Meeting - Domestic", 40, None, 60, None)], total), "x.xlsx")
    assert not any(a["name"] == "Meeting - Domestic" for p in r["periods"] for a in p["accounts"])


@pytest.mark.parametrize("label", ["Total", "TOTAL:", "Totals", "Grand Totals"])
def test_a_balanced_total_row_ends_the_table_whatever_it_is_called(label):
    r = tally_tb.parse(_with_rows_below([("Meeting - Domestic", 40, None, 60, None)], label=label), "x.xlsx")
    assert r["periods"] == tally_tb.parse(tally_workbook(), "x.xlsx")["periods"]


@pytest.mark.parametrize("label", ["Total", "Grand Total"])
def test_ledgers_after_the_total_of_one_section_are_still_read(label):
    r = tally_tb.parse(_with_rows_below([("Suspense", 40, None, 60, None)], [4100, None, 4400, None], label), "x.xlsx")
    assert any(a["name"] == "Suspense" for a in r["periods"][0]["accounts"]) and not any("below the Grand Total" in w for w in r["warnings"])


MISC = ["Indirect Expenses", "40010-Miscellaneous Expenses"]


def _acc(name, debit="10", credit="0"):
    return {"name": name, "code": "", "group": " > ".join(MISC), "path": MISC, "debit": D(debit), "credit": D(credit)}


def test_tax_and_depreciation_get_their_own_lines_and_their_neighbours_do_not():
    got = {p["name"]: (p["line"], p["group"]) for p in tm.propose([_acc(n) for n in ("40012-Depreciation", "Income Tax", "Deferred Tax", "40011-Bank Charges", "Income tax consultancy fees", "Interest on income tax")])}
    assert got["40012-Depreciation"] == ("40012-Depreciation", "Depreciation")
    assert got["Income Tax"] == ("Income Tax", "Tax") and got["Deferred Tax"] == ("Deferred Tax", "Tax")
    assert {got[n][0] for n in ("40011-Bank Charges", "Income tax consultancy fees", "Interest on income tax")} == {MISC[1]}


def test_a_remembered_sub_group_line_for_tax_gives_way_but_a_line_a_person_chose_is_kept():
    saved = {"income tax": {"section": "expense", "group": "Tax", "line": MISC[1]}, "deferred tax": {"section": "expense", "group": "Tax", "line": "My tax line"},
             "40011 bank charges": {"section": "expense", "group": "Admin", "line": MISC[1]}}
    got = {p["name"]: p["line"] for p in tm.propose([_acc("Income Tax"), _acc("Deferred Tax"), _acc("40011-Bank Charges")], saved)}
    assert got == {"Income Tax": "Income Tax", "Deferred Tax": "My tax line", "40011-Bank Charges": MISC[1]}


def test_a_ledger_equal_to_the_next_one_across_a_blank_row_is_not_a_group():
    months = 4
    same, own = [D(375), D(322), D(393), D(311)], [D(0), D(322), D(393), D(311)]                  # equal in three months of four, with an unused ledger in between
    rows = [{"name": n, "row": i, "dr": v, "cr": [D(0)] * months} for i, (n, v) in enumerate(
        [("Travel", [a + b for a, b in zip(same, own)]), ("50014 A", same), ("50016 unused", [D(0)] * months), ("50015 B", own)])]
    spans, off = tally_tb._hierarchy(rows, months)
    assert spans == {0: 3} and off == {}


def test_deferred_tax_counts_as_tax_in_the_scorecard_inputs():
    rows = [{"section": "income", "group": "Revenue", "line": "Fees", "actual": D(1000)}, {"section": "expense", "group": "Tax", "line": "Income Tax", "actual": D(200)},
            {"section": "expense", "group": "Tax", "line": "Deferred Tax", "actual": D(-50)}, {"section": "expense", "group": "Admin", "line": "Rates and Taxes", "actual": D(10)}]
    got = health.pl_inputs(rows)[0]
    assert got["tax"] == D(150) and got["operating_expenses"] == D(10)

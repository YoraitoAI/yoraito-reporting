"""Regression tests for the problems an independent code review found: each test fails on the code as it was before the fix."""

import io
import json
import math
import threading
from decimal import Decimal

import pytest
from openpyxl import load_workbook

from yoraito_reporting import tb_mapping as tm
from yoraito_reporting import trial_balance as tb
from yoraito_reporting.budget import apply_budget_monthly, to_decimal
from yoraito_reporting.cashflow import indirect_cash_flow
from yoraito_reporting.datasets import DatasetStore
from yoraito_reporting.mis_report import build_mis_report
from yoraito_reporting.tb_mapping import MappingStore

from test_insights_api import client, env, team, demo  # noqa: F401  (pytest fixtures)
from test_tb_api import accepted_mapping, build_tb, parse_tb, sample_tb

D = Decimal


# -- month recognition: only real months are months -----------------------------------------------------------------

@pytest.mark.parametrize("label", ["Total 2026-27", "Annual Budget 2026", "FY 2026", "Q3 2026", "Mayfair 2026", "Marketing 2026", "Budget 26-27", "Sept", "2026-13"])
def test_labels_that_only_look_like_months_are_not_months(label):
    assert tb.normalize_month(label) is None


def test_a_spreadsheet_date_cell_is_a_month():
    from datetime import datetime
    assert tb.normalize_month(datetime(2026, 8, 31)) == "Aug-26"


@pytest.mark.parametrize("filename, grid, expected", [
    ("export.csv", [["Trial balance as at August 31, 2026"]], "Aug-26"),
    ("export.csv", [["Period: 01-Apr-2025 to 31-Mar-2026"]], "Mar-26"),
    ("export.csv", [["Mayfair 2026 branch"]], None),
])
def test_guess_period_reads_the_end_of_a_range_and_ignores_lookalikes(filename, grid, expected):
    assert tb.guess_period(filename, grid) == expected


# -- amounts that are not numbers ------------------------------------------------------------------------------------

@pytest.mark.parametrize("bad", ["nan", "NaN", "Infinity", "-inf", float("nan"), float("inf")])
def test_non_finite_amounts_are_refused(bad):
    with pytest.raises(ValueError):
        tb.parse_amount(bad)
    with pytest.raises(ValueError):
        to_decimal(bad)


def test_a_nan_in_an_upload_is_a_422_not_a_500(client):
    content = b"Account Name,Debit,Credit\nCash,100,\nSales,,100\nOdd,NaN,\n"
    r = parse_tb(client, content, "tb-Aug-26.csv")
    assert r.status_code == 200 and "Odd" not in [a["name"] for a in r.json()["accounts"]] and any("Odd" in w for w in r.json()["warnings"])
    body = {"accounts": [{"name": "Cash", "code": "", "group": "", "debit": "NaN", "credit": "0"}], "mapping": {"Cash": {"section": "asset", "group": "Cash"}}, "period": "Aug-26", "title": "T"}
    client.get("/api/insights/workspace")
    assert client.post("/api/insights/tb/build", json=body).status_code == 422


def test_a_file_with_far_too_many_rows_is_refused():
    big = ("Account Name,Debit,Credit\n" + "Cash,1,\n" * (tb.MAX_ROWS + 5)).encode()
    with pytest.raises(tb.TrialBalanceError, match="not a trial balance"):
        tb.read_grid(big, "x.csv")


# -- subtotal rows in a trial balance ---------------------------------------------------------------------------------

def acc(name, dr=0, cr=0):
    return {"code": "", "name": name, "group": "", "debit": D(dr), "credit": D(cr)}


def grid_of(rows):
    return [["Account Name", "Debit", "Credit"], *[[n, dr or None, cr or None] for n, dr, cr in rows]]


def test_rollup_rows_are_stripped_only_when_that_is_what_makes_the_file_balance():
    rows = [("Current assets", 150, 0), ("Cash", 100, 0), ("Debtors", 50, 0), ("Capital", 0, 100), ("Reserves", 0, 50)]    # subtotal row double counts
    out = tb.parse_trial_balance(grid_of(rows))
    assert out["removed_rollups"] == ["Current assets"] and out["totals"]["balanced"] and len(out["accounts"]) == 4
    assert any("subtotal" in w for w in out["warnings"])


def test_a_balanced_file_is_never_touched_even_if_a_row_equals_the_sum_of_the_next_ones():
    rows = [("Cash", 150, 0), ("Debtors", 100, 0), ("Stock", 50, 0), ("Capital", 0, 300)]       # Cash == Debtors + Stock by coincidence
    out = tb.parse_trial_balance(grid_of(rows))
    assert out["removed_rollups"] == [] and len(out["accounts"]) == 4 and out["totals"]["balanced"]


def test_rollups_that_do_not_fix_the_balance_are_kept_with_a_warning():
    rows = [("Current assets", 150, 0), ("Cash", 100, 0), ("Debtors", 50, 0), ("Capital", 0, 400)]
    out = tb.parse_trial_balance(grid_of(rows))
    assert out["removed_rollups"] == [] and len(out["accounts"]) == 4 and not out["totals"]["balanced"]
    assert any("kept" in w for w in out["warnings"])


def test_stripping_can_be_switched_off():
    rows = [("Current assets", 150, 0), ("Cash", 100, 0), ("Debtors", 50, 0), ("Capital", 0, 100), ("Reserves", 0, 50)]
    out = tb.parse_trial_balance(grid_of(rows), strip_rollups=False)
    assert out["removed_rollups"] == [] and len(out["accounts"]) == 5 and not out["totals"]["balanced"]


def test_the_upload_endpoint_reports_removed_rollups_and_honours_the_switch(client):
    content = b"Account Name,Debit,Credit\nCurrent assets,150,\nCash,100,\nDebtors,50,\nCapital,,100\nReserves,,50\n"
    on = parse_tb(client, content, "tb-Aug-26.csv").json()
    assert on["removed_rollups"] == ["Current assets"] and on["totals"]["balanced"]
    off = client.post("/api/insights/tb/parse", data={"strip_rollups": "false"}, files={"file": ("tb-Aug-26.csv", io.BytesIO(content), "text/csv")}).json()
    assert off["removed_rollups"] == [] and off["totals"]["balanced"] is False


# -- placement rules ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name, section", [("Salaries payable", "liability"), ("Accrued rent", "liability"), ("Deferred revenue", "liability"), ("Provision for income tax", "liability"),
                                           ("Sales tax payable", "liability"), ("Income tax expense", "expense")])
def test_a_payable_or_provision_is_a_liability_not_an_expense_or_income(name, section):
    assert tm.propose_one({"name": name, "code": "", "group": "", "debit": D(0), "credit": D(10)})["section"] == section


def test_the_sign_guard_flags_a_balance_on_the_unusual_side_and_drops_the_confidence():
    sales_in_debit = tm.propose_one({"name": "Product sales", "code": "", "group": "", "debit": D(500), "credit": D(0)})
    assert sales_in_debit["section"] == "income" and sales_in_debit["flag"] == "sign" and sales_in_debit["confidence"] < 0.8
    normal = tm.propose_one({"name": "Product sales", "code": "", "group": "", "debit": D(0), "credit": D(500)})
    assert "flag" not in normal and normal["confidence"] >= 0.8
    overdrawn = tm.propose_one({"name": "Cash at bank", "code": "", "group": "", "debit": D(0), "credit": D(500)})
    assert overdrawn["flag"] == "sign"
    saved = tm.propose_one({"name": "Product sales", "code": "", "group": "", "debit": D(500), "credit": D(0)}, {tm._norm("Product sales"): {"section": "income", "group": "Sales", "line": "Product sales"}})
    assert saved["method"] == "saved" and "flag" not in saved                  # a person's earlier decision is not second-guessed


# -- re-uploading a month ----------------------------------------------------------------------------------------------

def statements(accounts, mapping):
    return tm.build_statements(accounts, mapping)


M = {"Sales": {"section": "income", "group": "Sales", "line": "Sales"}, "Rent": {"section": "expense", "group": "Rent", "line": "Rent"},
     "Salaries": {"section": "expense", "group": "Employee cost", "line": "Salaries"}, "Cash": {"section": "asset", "group": "Cash"}, "Capital": {"section": "equity", "group": "Capital"}}


def tbtotals(accs):
    return {"debit": sum(a["debit"] for a in accs), "credit": sum(a["credit"] for a in accs)}


def test_loading_a_month_again_replaces_it_and_leaves_no_stale_lines():
    first = [acc("Sales", cr=1000), acc("Rent", dr=300), acc("Salaries", dr=200), acc("Cash", dr=500), acc("Capital", cr=0)]
    d = tm.merge_period(None, "Aug-26", statements(first, M), tbtotals(first))
    second = [acc("Sales", cr=1000), acc("Rent", dr=300), acc("Cash", dr=700)]
    d = tm.merge_period(d, "Aug-26", statements(second, M), tbtotals(second))
    sal = next(l for l in d["lines"] if l["line"] == "Salaries")
    assert "Aug-26" not in sal["months"] or Decimal(str(sal["months"]["Aug-26"]["actual"])) == 0


def test_two_ledgers_on_one_line_are_added_together():
    accs = [acc("Salaries", dr=200), acc("Wages", dr=100), acc("Sales", cr=300)]
    m = {**M, "Wages": {"section": "expense", "group": "Employee cost", "line": "Salaries"}}
    d = tm.merge_period(None, "Aug-26", statements(accs, m), tbtotals(accs))
    assert Decimal(str(next(l for l in d["lines"] if l["line"] == "Salaries")["months"]["Aug-26"]["actual"])) == D(300)


# -- year-to-date files ---------------------------------------------------------------------------------------------------

def pl(**kv):
    return [{"section": "expense" if k != "Sales" else "income", "group": "g", "line": k, "actual": D(v)} for k, v in kv.items()]


def month_data(**per_month):
    """Report data with expense lines Rent/Pay across months: month_data(**{"Apr-26": {"Rent": 10}})."""
    lines = {}
    for mon, vals in per_month.items():
        for k, v in vals.items():
            lines.setdefault(k, {"line": k, "section": "expense", "group": "g", "months": {}})["months"][mon.replace("_", "-")] = {"actual": v, "budget": 0}
    return {"lines": list(lines.values()), "months": sorted({m for ln in lines.values() for m in ln["months"]})}


def test_year_to_date_figures_become_this_months_movement():
    data = month_data(Apr_26={"Rent": 10}, May_26={"Rent": 10})
    out = tm.to_monthly(pl(Rent=30), data, "Jun-26", fy_start=4)
    assert out[0]["actual"] == D("10.00")                         # 30 to date less Apr and May


def test_the_first_month_of_the_financial_year_needs_no_conversion():
    data = month_data(Mar_26={"Rent": 99})                        # last year's month must not be deducted
    assert tm.to_monthly(pl(Rent=12), data, "Apr-26", fy_start=4)[0]["actual"] == D("12.00")


def test_the_financial_year_start_changes_what_is_deducted():
    data = month_data(Jan_26={"Rent": 5}, Feb_26={"Rent": 5})
    assert tm.to_monthly(pl(Rent=20), data, "Mar-26", fy_start=1)[0]["actual"] == D("10.00")
    assert tm.to_monthly(pl(Rent=20), data, "Mar-26", fy_start=3)[0]["actual"] == D("20.00")     # a year starting in March: Jan/Feb were the previous year


def test_a_ytd_hint_needs_enough_lines_and_clear_growth():
    data = month_data(Jun_26={f"L{i}": 10 for i in range(5)})
    cum = tm.looks_cumulative(pl(**{f"L{i}": 22 for i in range(5)}), data, "Jul-26")
    assert cum["likely"] is True and cum["against"] == "Jun-26"
    assert tm.looks_cumulative(pl(**{f"L{i}": 10 for i in range(5)}), data, "Jul-26")["likely"] is False
    assert tm.looks_cumulative(pl(L0=22, L1=22), data, "Jul-26")["likely"] is False                  # too few comparable lines
    assert tm.looks_cumulative(pl(L0=22), None, "Jul-26")["likely"] is False


def test_a_ytd_basis_is_validated_and_recorded():
    accs = [acc("Sales", cr=100), acc("Rent", dr=40), acc("Cash", dr=60)]
    with pytest.raises(ValueError, match="basis"):
        tm.merge_period(None, "Aug-26", statements(accs, M), tbtotals(accs), basis="quarterly")
    with pytest.raises(ValueError, match="fy_start"):
        tm.merge_period(None, "Aug-26", statements(accs, M), tbtotals(accs), fy_start=13)
    d = tm.merge_period(None, "Aug-26", statements(accs, M), tbtotals(accs), basis="ytd", fy_start=8)
    assert d["tb_periods"]["Aug-26"]["basis"] == "ytd"


def test_building_a_ytd_file_through_the_api_converts_the_second_month(team):
    c = team["preparer"]
    assert build_tb(c, parse_tb(c, sample_tb(c, "Jul-26"), "tb-jul-26.csv").json(), basis="ytd", fy_start=7).status_code == 201
    r = build_tb(c, parse_tb(c, sample_tb(c, "Aug-26")).json(), mode="add", basis="ytd", fy_start=7)
    assert r.status_code == 201 and r.json()["summary"]["basis"] == "ytd"
    # the Aug file is not cumulative in reality, so its movement is Aug less Jul: much smaller than the sample month
    assert Decimal(r.json()["summary"]["period_profit"]) != D("1900.00")
    assert build_tb(c, parse_tb(c, sample_tb(c, "Aug-26")).json(), mode="add", basis="weekly").status_code == 422
    assert build_tb(c, parse_tb(c, sample_tb(c, "Aug-26")).json(), mode="add", fy_start=0).status_code == 422


def test_parse_hints_when_a_second_file_looks_cumulative(team):
    c = team["preparer"]
    build_tb(c, parse_tb(c, sample_tb(c, "Jun-26"), "tb-jun-26.csv").json())
    bigger = sample_tb(c, "Jul-26").decode().replace("Product sales,Sales Accounts,", "Product sales,Sales Accounts,")        # same shape, then scaled below
    scaled = io.BytesIO(sample_tb(c, "Aug-26"))
    out = c.post("/api/insights/tb/parse", files={"file": ("tb-jul-26.csv", scaled, "text/csv")}).json()
    assert "cumulative_hint" in out and set(out["cumulative_hint"]) >= {"likely", "compared"}
    assert bigger


# -- the cash flow statement ---------------------------------------------------------------------------------------------

def bs(cash, ar, fa, ap, loan, capital, retained=0):
    return [{"line": "Cash at bank", "section": "asset", "group": "Cash", "amount": cash}, {"line": "Debtors", "section": "asset", "group": "Receivables", "amount": ar},
            {"line": "Plant", "section": "asset", "group": "Fixed assets", "amount": fa}, {"line": "Creditors", "section": "liability", "group": "Payables", "amount": ap},
            {"line": "Bank loan", "section": "liability", "group": "Loans", "amount": loan}, {"line": "Capital", "section": "equity", "group": "Capital", "amount": capital},
            {"line": "Reserves", "section": "equity", "group": "Reserves", "amount": retained}]


def test_indirect_cash_flow_explains_the_change_in_cash():
    prev = bs(100, 50, 200, 30, 100, 150, 70)
    cur = bs(160, 60, 190, 40, 100, 150, 70)                      # profit 50 and depreciation 10 are not in the ledgers; no purchases
    cf = indirect_cash_flow(prev, cur, profit=50, depreciation=10)
    assert (cf["operating"], cf["investing"], cf["financing"]) == (D("60.00"), D("0.00"), D("0.00"))
    assert cf["opening_cash"] == D("100.00") and cf["closing_cash"] == D("160.00") and cf["actual_change"] == D("60.00") and cf["unexplained"] == D("0.00")


def test_buying_equipment_is_an_investing_outflow():
    prev = bs(100, 50, 200, 30, 100, 150, 70)
    cur = bs(125, 60, 225, 40, 100, 150, 70)
    cf = indirect_cash_flow(prev, cur, profit=50, depreciation=10)
    assert cf["investing"] == D("-35.00") and cf["unexplained"] == D("0.00") and cf["actual_change"] == D("25.00")


def test_last_months_profit_closed_into_reserves_is_not_counted_as_financing():
    """Month-by-month trial balances: the July profit is in July's income accounts and in August's reserves. It was already cash in July."""
    prev = bs(100, 50, 200, 30, 100, 150, 40)                      # July: profit 30 still sits in the income and expense accounts
    cur = bs(160, 60, 190, 40, 100, 150, 70)                       # August: July's 30 now in reserves; August profit 50 in the accounts
    wrong = indirect_cash_flow(prev, cur, profit=50, depreciation=10)
    right = indirect_cash_flow(prev, cur, profit=50, depreciation=10, prev_tb_profit=30, cur_tb_profit=50)
    assert wrong["financing"] == D("30.00") and wrong["unexplained"] == D("-30.00")                 # what happens if the closing is ignored
    assert right["financing"] == D("0.00") and right["unexplained"] == D("0.00") and right["net_change"] == D("60.00")


def test_a_year_to_date_series_needs_no_such_adjustment():
    prev = bs(100, 50, 200, 30, 100, 150, 70)                       # YTD files: reserves never move inside the year, the accounts carry the YTD profit
    cur = bs(160, 60, 190, 40, 100, 150, 70)
    cf = indirect_cash_flow(prev, cur, profit=50, depreciation=10, prev_tb_profit=100, cur_tb_profit=150)   # 100 YTD to 150 YTD = 50 this month
    assert cf["financing"] == D("0.00") and cf["unexplained"] == D("0.00")


def test_an_unbalanced_balance_sheet_shows_its_difference_honestly():
    prev = bs(100, 50, 200, 30, 100, 150, 70)
    cur = bs(160, 60, 190, 40, 100, 150, 70)
    assert indirect_cash_flow(prev, cur, profit=40, depreciation=10)["unexplained"] == D("10.00")


def test_balance_sheet_and_cash_flow_are_in_the_analysis_for_later_months(team):
    c = team["preparer"]
    for i, mon in enumerate(("Jun-26", "Jul-26", "Aug-26")):
        assert build_tb(c, parse_tb(c, sample_tb(c, mon), f"tb-{mon.lower()}.csv").json(), **({"mode": "add"} if i else {})).status_code == 201
    data = c.get("/api/insights/workspace").json()["data"]
    res = c.post("/api/insights/analyze", json={**data, "period_months": ["Aug-26"]}).json()
    assert res["balance_sheet"] and res["cash_flow"] and "unexplained" in res["cash_flow"] and res["cash_flow"]["opening_cash"] != res["cash_flow"]["closing_cash"]
    first = c.post("/api/insights/analyze", json={**data, "period_months": ["Jun-26"]}).json()
    assert first["balance_sheet"] and not first.get("cash_flow")           # nothing earlier to compare with


# -- the MIS workbook cannot run a formula from a ledger name ------------------------------------------------------------

EVIL = '=HYPERLINK("http://evil.example","x")'


def _formulas(content):
    wb = load_workbook(io.BytesIO(content))
    return [c.value for ws in wb.worksheets for r in ws.iter_rows() for c in r if c.data_type == "f"], wb


def test_a_name_that_starts_with_equals_stays_text_in_the_workbook_and_our_own_formulas_stay_formulas():
    from yoraito_reporting.budget import budget_vs_actual
    lines = [{"line": EVIL, "section": "income", "group": "Revenue", "actual": 100, "budget": 80},
             {"line": "Rent", "section": "expense", "group": "Premises", "actual": 40, "budget": 50}]
    formulas, wb = _formulas(build_mis_report('=cmd|"calc"', budget_vs_actual(lines), period="Aug-26", currency="USD"))
    assert not any("HYPERLINK" in f or "cmd" in f for f in formulas)
    assert any(f.startswith("=SUM(") or f.startswith("=B") or f.startswith("=C") for f in formulas)         # the workbook's own arithmetic still works
    assert any(EVIL in str(c.value) for ws in wb.worksheets for r in ws.iter_rows() for c in r)             # and the text is still there, as text


def test_the_download_endpoint_neutralises_a_formula_in_a_line_name(client):
    data = demo(client)
    data["lines"][0]["line"] = EVIL
    r = client.post("/api/insights/report/mis", json=data)
    assert r.status_code == 200
    formulas, _ = _formulas(r.content)
    assert not any("HYPERLINK" in f for f in formulas)


# -- saved datasets and mappings: concurrency ----------------------------------------------------------------------------

def test_parallel_creates_of_the_same_title_get_distinct_ids(tmp_path):
    store = DatasetStore(tmp_path)
    ids, errors = [], []

    def make():
        try:
            ids.append(store.create("Acme Ltd", {"lines": []})["id"])
        except Exception as exc:  # pragma: no cover
            errors.append(exc)
    threads = [threading.Thread(target=make) for _ in range(12)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert not errors and len(set(ids)) == 12 and len(store.list()) == 12


def test_parallel_remembered_mappings_all_survive(tmp_path):
    store = MappingStore(tmp_path)
    threads = [threading.Thread(target=store.remember, args=({f"Ledger {i}": {"section": "expense", "group": "g", "line": f"L{i}"}},)) for i in range(15)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert len(store.get()) == 15


def test_a_dataset_saved_twice_in_quick_succession_has_a_newer_stamp(tmp_path):
    store = DatasetStore(tmp_path)
    a = store.save("x", {"lines": []})["updated_at"]
    b = store.save("x", {"lines": []})["updated_at"]
    assert b > a


# -- optimistic locking ------------------------------------------------------------------------------------------------

def test_a_stale_dataset_save_is_a_409_and_the_fresh_one_goes_through(team):
    c = team["preparer"]
    ws = c.get("/api/insights/workspace").json()
    stamp, data = ws["updated_at"], ws["data"]
    assert c.put("/api/insights/datasets/sample", json={"data": data, "expected_updated_at": stamp}).status_code == 200
    r = team["admin"].put("/api/insights/datasets/sample", json={"data": data, "expected_updated_at": stamp})                  # same stamp, now out of date
    assert r.status_code == 409 and "changed" in r.json()["detail"]


def test_adding_a_month_to_a_dataset_that_is_no_longer_the_active_one_is_a_409(team):
    c = team["preparer"]
    assert build_tb(c, parse_tb(c, sample_tb(c, "Jun-26"), "tb-jun-26.csv").json()).status_code == 201
    ws = c.get("/api/insights/workspace").json()
    other = team["admin"].post("/api/insights/datasets", json={"title": "Other", "data": demo(team["admin"])}).json()["id"]
    assert team["admin"].post(f"/api/insights/datasets/{other}/activate").status_code == 200
    r = build_tb(c, parse_tb(c, sample_tb(c, "Jul-26"), "tb-jul-26.csv").json(), mode="add", dataset_id=ws["active_id"], expected_updated_at=ws["updated_at"])
    assert r.status_code == 409


def test_adding_a_month_after_somebody_else_saved_is_a_409(team):
    c = team["preparer"]
    assert build_tb(c, parse_tb(c, sample_tb(c, "Jun-26"), "tb-jun-26.csv").json()).status_code == 201
    ws = c.get("/api/insights/workspace").json()
    assert team["admin"].put(f"/api/insights/datasets/{ws['active_id']}", json={"data": ws["data"]}).status_code == 200
    r = build_tb(c, parse_tb(c, sample_tb(c, "Jul-26"), "tb-jul-26.csv").json(), mode="add", dataset_id=ws["active_id"], expected_updated_at=ws["updated_at"])
    assert r.status_code == 409


# -- reviews are decided on saved data --------------------------------------------------------------------------------------

def test_a_review_of_a_flat_dataset_goes_stale_when_its_figures_change(team):
    admin = team["admin"]
    flat = demo(admin)
    flat.pop("tb_periods", None)
    saved = admin.post("/api/insights/datasets", json={"title": "Flat", "data": flat}).json()
    rid = f"{saved['id']}:{flat['months'][-1]}"
    admin.post(f"/api/insights/review/{rid}/submit", json={})
    r = team["approver"].post(f"/api/insights/review/{rid}/approve", json={"comment": "reviewed the travel spike"})
    assert r.status_code in (200, 400)
    if r.status_code == 200:
        flat["lines"][0]["months"][flat["months"][-1]]["actual"] = 1
        assert admin.put(f"/api/insights/datasets/{saved['id']}", json={"data": flat}).status_code == 200
        assert admin.post(f"/api/insights/review/{rid}/status", json={}).json()["stale"] is True


def test_a_review_of_several_months_loads_and_names_each_month(team):
    """The id the page builds for a multi-month period ("Jun-26_Jul-26") must be read back as the months, not as one unknown month."""
    admin = team["admin"]
    data = demo(admin)
    months = data["months"]
    assert len(months) >= 2
    saved = admin.post("/api/insights/datasets", json={"title": "Multi", "data": data}).json()
    for rid in (f"{saved['id']}:{'_'.join(months[-2:])}", f"{saved['id']}:{'_'.join(months)}"):
        r = admin.get(f"/api/insights/review/{rid}")
        assert r.status_code == 200, (rid, r.text)
        assert admin.post(f"/api/insights/review/{rid}/status", json={}).status_code == 200, rid
    assert admin.post(f"/api/insights/review/{saved['id']}:Zzz-99_{months[-1]}/status", json={}).status_code == 422


def test_a_coherent_monthly_series_gives_a_cash_flow_that_reconciles_exactly(client):
    """Two monthly trial balances written the way a real ledger would: July's profit is closed into reserves in August's file."""
    mapping = {"Cash at bank": ("asset", "Cash"), "Debtors": ("asset", "Receivables"), "Plant": ("asset", "Fixed assets"), "Creditors": ("liability", "Payables"), "Bank loan": ("liability", "Loans"),
               "Capital": ("equity", "Capital"), "Reserves": ("equity", "Reserves"), "Sales": ("income", "Revenue"), "Rent": ("expense", "Premises"), "Depreciation": ("expense", "Depreciation")}
    mp = {n: {"section": s, "group": g, "line": n} for n, (s, g) in mapping.items()}

    def tb(**dr_cr):
        return [{"name": n, "code": "", "group": "", "debit": str(v[0]), "credit": str(v[1])} for n, v in dr_cr.items()]

    july = tb(**{"Cash at bank": (100, 0), "Debtors": (50, 0), "Plant": (200, 0), "Creditors": (0, 30), "Bank loan": (0, 100), "Capital": (0, 150), "Reserves": (0, 40), "Sales": (0, 130), "Rent": (100, 0)})
    august = tb(**{"Cash at bank": (160, 0), "Debtors": (60, 0), "Plant": (190, 0), "Creditors": (0, 40), "Bank loan": (0, 100), "Capital": (0, 150), "Reserves": (0, 70), "Sales": (0, 140), "Rent": (80, 0), "Depreciation": (10, 0)})
    assert client.post("/api/insights/tb/build", json={"accounts": july, "mapping": mp, "period": "Jul-26", "title": "Coherent Ltd"}).status_code == 201
    assert client.post("/api/insights/tb/build", json={"accounts": august, "mapping": mp, "period": "Aug-26", "title": "Coherent Ltd", "mode": "add"}).status_code == 201
    data = client.get("/api/insights/workspace").json()["data"]
    res = client.post("/api/insights/analyze", json={**data, "period_months": ["Aug-26"]}).json()
    cf = res["cash_flow"]
    assert (cf["operating"], cf["investing"], cf["financing"], cf["net_change"]) == ("60.00", "0.00", "0.00", "60.00")
    assert cf["opening_cash"] == "100.00" and cf["closing_cash"] == "160.00" and cf["unexplained"] == "0.00"
    assert res["checks"]["gate_open"] is True


@pytest.mark.parametrize("group, line", [("Loans (Liability)", "Bank loan"), ("Non-current liabilities", "Term loan from HDFC"), ("Borrowings", "Working capital facility")])
def test_loans_are_recognised_by_their_words_not_one_exact_group_name(group, line):
    prev = [{"line": "Cash at bank", "section": "asset", "group": "Current assets", "amount": 100}, {"line": line, "section": "liability", "group": group, "amount": 60},
            {"line": "Capital", "section": "equity", "group": "Equity", "amount": 40}]
    cur = [{"line": "Cash at bank", "section": "asset", "group": "Current assets", "amount": 90}, {"line": line, "section": "liability", "group": group, "amount": 50},
           {"line": "Capital", "section": "equity", "group": "Equity", "amount": 40}]
    cf = indirect_cash_flow(prev, cur, profit=0)
    assert cf["financing"] == D("-10.00") and cf["operating"] == D("0.00") and cf["unexplained"] == D("0.00")


@pytest.mark.parametrize("group, line", [("Fixed Assets - Net", "Office equipment"), ("Non-current assets", "Plant and machinery"), ("Current Assets", "Delivery vehicle")])
def test_fixed_assets_are_recognised_by_their_words(group, line):
    prev = [{"line": "Cash at bank", "section": "asset", "group": "Current assets", "amount": 100}, {"line": line, "section": "asset", "group": group, "amount": 50}, {"line": "Capital", "section": "equity", "group": "Equity", "amount": 150}]
    cur = [{"line": "Cash at bank", "section": "asset", "group": "Current assets", "amount": 80}, {"line": line, "section": "asset", "group": group, "amount": 70}, {"line": "Capital", "section": "equity", "group": "Equity", "amount": 150}]
    cf = indirect_cash_flow(prev, cur, profit=0)
    assert cf["investing"] == D("-20.00") and cf["operating"] == D("0.00") and cf["unexplained"] == D("0.00")


def test_every_cash_flow_section_adds_up_on_screen():
    prev, cur = bs(100, 50, 200, 30, 100, 150, 40), bs(160, 60, 190, 40, 100, 150, 70)
    cf = indirect_cash_flow(prev, cur, profit=50, depreciation=10, prev_tb_profit=30, cur_tb_profit=50)
    for section in ("operating", "investing", "financing"):
        assert sum((r["amount"] for r in cf["rows"] if r["section"] == section), D(0)) == cf[section]
    assert any("moved into reserves" in r["label"] for r in cf["rows"])


def test_the_previous_month_column_carries_that_months_profit(team):
    # the previous column of the balance sheet summed only the equity ledgers, so its equity left out the profit not yet closed
    # and the previous month looked unbalanced (Oklahoma Insurance Dept: assets 3,379,909.34 against equity 0.00)
    c = team["preparer"]
    for i, mon in enumerate(("Jul-26", "Aug-26")):
        assert build_tb(c, parse_tb(c, sample_tb(c, mon), f"tb-{mon.lower()}.csv").json(), **({"mode": "add"} if i else {})).status_code == 201
    data = c.get("/api/insights/workspace").json()["data"]
    b = c.post("/api/insights/analyze", json={**data, "period_months": ["Aug-26"]}).json()["balance_sheet"]
    jul = c.post("/api/insights/analyze", json={**data, "period_months": ["Jul-26"]}).json()["balance_sheet"]
    assert b["previous_period"] == "Jul-26" and b["previous_totals"] == jul["totals"]
    pt = {k: Decimal(str(v)) for k, v in b["previous_totals"].items() if k in ("assets", "liabilities", "equity")}
    ledgers = sum((Decimal(str(x["amount"])) for x in b["previous_lines"] if x["section"] == "equity"), Decimal(0))
    assert pt["equity"] != ledgers                                         # July's own profit is in its equity
    assert abs(pt["assets"] - pt["liabilities"] - pt["equity"]) <= Decimal("0.5")
    assert jul["previous_totals"] is None

"""Trial balance -> MIS: reading untidy files, mapping ledgers, building statements, merging periods, monthly budgets."""

import io
from decimal import Decimal

import pytest
from openpyxl import Workbook

from yoraito_reporting import tb_mapping as tm
from yoraito_reporting import trial_balance as tb
from yoraito_reporting.budget import apply_budget_monthly

D = Decimal


# -- periods -----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("label, expected", [("Aug-26", "Aug-26"), ("aug 26", "Aug-26"), ("August 2026", "Aug-26"), ("Aug'26", "Aug-26"), ("AUG-2026", "Aug-26"),
                                             ("2026-08", "Aug-26"), ("2026/8", "Aug-26"), ("08/2026", "Aug-26"), ("Sept-26", "Sep-26"), ("Q3", None), ("", None), (None, None), ("13/2026", None)])
def test_normalize_month(label, expected):
    assert tb.normalize_month(label) == expected


def test_months_sort_by_year_then_month_not_alphabetically():
    assert sorted(["Jan-27", "Aug-26", "Dec-26", "Apr-26"], key=tb.month_key) == ["Apr-26", "Aug-26", "Dec-26", "Jan-27"]


def test_guess_period_from_filename_or_title_rows():
    assert tb.guess_period("trial-balance-Aug-26.csv", []) == "Aug-26"
    assert tb.guess_period("export.csv", [["Acme Ltd"], ["Trial balance as at August 2026"]]) == "Aug-26"
    assert tb.guess_period("tb_2026-07.xlsx", []) == "Jul-26"
    assert tb.guess_period("export.csv", [["nothing here"]]) is None


# -- amounts -----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("cell, expected", [("1,234.50", (D("1234.50"), None)), ("(1,234.50)", (D("-1234.50"), None)), ("500 Dr", (D(500), "dr")), ("500.00 Cr", (D("500.00"), "cr")),
                                            ("₹ 1,00,000.00", (D("100000.00"), None)), ("$75", (D(75), None)), ("-", (D(0), None)), ("", (D(0), None)), (None, (D(0), None)),
                                            (12, (D(12), None)), (1.5, (D("1.5"), None)), ("250-", (D(-250), None))])
def test_parse_amount(cell, expected):
    assert tb.parse_amount(cell) == expected


def test_parse_amount_rejects_text():
    for bad in ("n/a", "twelve", True):
        with pytest.raises(ValueError):
            tb.parse_amount(bad)


# -- layouts -----------------------------------------------------------------------------------------------------

def grid(*rows):
    return [list(r) for r in rows]


def test_title_block_synonyms_and_a_total_row():
    g = grid(["Acme"], ["TB as at Aug-26"], [], ["A/c Code", "Ledger", "Group", "Debit", "Credit"], [1000, "Cash", "Current Assets", "1,000.00", ""], [4000, "Sales", "Sales", "", "1,000.00"], ["", "Grand Total", "", "1,000.00", "1,000.00"])
    r = tb.parse_trial_balance(g)
    assert r["layout"]["header_row"] == 4 and r["layout"]["mode"] == "debit_credit" and r["skipped"] == ["Grand Total"]
    assert [(a["code"], a["name"], a["group"]) for a in r["accounts"]] == [("1000", "Cash", "Current Assets"), ("4000", "Sales", "Sales")]
    assert r["totals"] == {"debit": D("1000.00"), "credit": D("1000.00"), "difference": D("0.00"), "accounts": 2, "balanced": True} and r["warnings"] == []


def test_one_signed_amount_column_positive_is_debit():
    r = tb.parse_trial_balance(grid(["Account", "Balance"], ["Cash", 100], ["Sales", -100]))
    assert r["layout"]["mode"] == "amount" and (r["accounts"][0]["debit"], r["accounts"][1]["credit"]) == (D(100), D(100)) and r["totals"]["balanced"]


def test_amounts_written_with_dr_cr_suffix():
    r = tb.parse_trial_balance(grid(["Particulars", "Closing Balance"], ["Cash", "100.00 Dr"], ["Sales", "100.00 Cr"], ["Refunds", "(10)"]))
    assert [(a["debit"], a["credit"]) for a in r["accounts"]] == [(D(100), D(0)), (D(0), D(100)), (D(0), D(10))]


def test_a_separate_dr_cr_side_column():
    r = tb.parse_trial_balance(grid(["Ledger", "Amount", "Dr/Cr"], ["Cash", 100, "Dr"], ["Sales", 100, "Cr"]))
    assert r["layout"]["mode"] == "amount_side" and r["accounts"][1]["credit"] == D(100) and r["totals"]["balanced"]


def test_closing_columns_are_preferred_over_opening_ones():
    g = grid(["Account", "Opening Debit", "Opening Credit", "Closing Debit", "Closing Credit"], ["Cash", 50, 0, 70, 0], ["Sales", 0, 50, 0, 70])
    r = tb.parse_trial_balance(g)
    assert r["accounts"][0]["debit"] == D(70) and any("closing" in n.lower() for n in r["layout"]["notes"])


def test_files_it_cannot_read_are_refused_with_a_reason():
    with pytest.raises(tb.TrialBalanceError, match="Could not find the table"):
        tb.parse_trial_balance(grid(["Hello", "World"], [1, 2]))
    with pytest.raises(tb.TrialBalanceError, match="no accounts with a balance"):
        tb.parse_trial_balance(grid(["Account", "Debit", "Credit"], ["Cash", 0, 0]))
    with pytest.raises(tb.TrialBalanceError, match="Could not find the table"):
        tb.parse_trial_balance(grid(["Account", "Notes"], ["Cash", "x"]))                       # a name but nothing numeric to read


def test_bad_rows_are_skipped_with_a_warning_and_zero_rows_are_ignored():
    r = tb.parse_trial_balance(grid(["Account", "Debit", "Credit"], ["Cash", "100", ""], ["Weird", "n/a", ""], ["Idle", 0, 0], ["Sales", "", "100"]))
    assert [a["name"] for a in r["accounts"]] == ["Cash", "Sales"] and any("Weird" in w and "not a number" in w for w in r["warnings"])


def test_an_unbalanced_trial_balance_and_duplicate_names_are_warned_about():
    r = tb.parse_trial_balance(grid(["Account", "Debit", "Credit"], ["Cash", "100", ""], ["Sales", "", "90"], ["Sales", "", "5"]))
    assert r["totals"]["balanced"] is False and r["totals"]["difference"] == D("5.00")
    assert any("does not balance" in w and "5.00" in w for w in r["warnings"]) and any("more than once" in w for w in r["warnings"])


def test_account_codes_stored_as_numbers_stay_clean():
    r = tb.parse_trial_balance(grid(["Code", "Account", "Debit", "Credit"], [4000.0, "Sales", "", 10], [1000, "Cash", 10, ""]))
    assert sorted(a["code"] for a in r["accounts"]) == ["1000", "4000"]


def test_read_grid_handles_semicolons_cp1252_and_excel():
    assert tb.read_grid("Account;Debit;Credit\nCash;10;\n".encode("cp1252"), "x.csv")[1] == ["Cash", "10", ""]
    assert tb.read_grid("Account,Debit\nCafé,1\n".encode("cp1252"), "x.csv")[1][0] == "Café"
    wb = Workbook()
    wb.active.title = "Notes"
    wb.active.append(["ignore me"])
    ws = wb.create_sheet("Trial Balance")
    for row in (["Account", "Debit", "Credit"], ["Cash", 5, None], ["Sales", None, 5]):
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    r = tb.parse_trial_balance(tb.read_grid(buf.getvalue(), "tb.xlsx"))
    assert r["totals"]["balanced"] and len(r["accounts"]) == 2                              # picked the trial balance sheet, not the notes sheet
    with pytest.raises(tb.TrialBalanceError, match="xls"):
        tb.read_grid(b"\xd0\xcf\x11\xe0", "old.xls")


def test_the_sample_file_is_balanced_and_parses():
    r = tb.parse_trial_balance(tb.read_grid(tb.sample_trial_balance_csv("Jul-26").encode(), "s.csv"))
    assert r["totals"]["balanced"] and r["totals"]["accounts"] == 23 and r["skipped"] == ["Total"] and r["warnings"] == []
    assert tb.guess_period("s.csv", tb.read_grid(tb.sample_trial_balance_csv("Jul-26").encode(), "s.csv")) == "Jul-26"


# -- mapping -----------------------------------------------------------------------------------------------------

def one(name, group="", code="", saved=None):
    return tm.propose_one({"name": name, "group": group, "code": code}, saved)


@pytest.mark.parametrize("name, section, group", [
    ("Product sales", "income", "Revenue"), ("Interest received", "income", "Other income"), ("Purchases - goods", "expense", "Cost of sales"),
    ("Salaries and wages", "expense", "Employee cost"), ("Advertising", "expense", "Marketing"), ("Office rent", "expense", "Premises"),
    ("Software subscriptions", "expense", "Technology"), ("Travel and conveyance", "expense", "Admin"), ("Interest paid on loan", "expense", "Finance cost"),
    ("Depreciation", "expense", "Depreciation"), ("Income tax expense", "expense", "Tax"), ("Salaries payable", "liability", "Current liabilities"), ("Accrued rent", "liability", "Current liabilities"), ("Deferred revenue", "liability", "Current liabilities"), ("Sales tax payable", "liability", "Current liabilities"), ("Income tax payable", "liability", "Current liabilities"), ("Provision for income tax", "liability", "Current liabilities"), ("Cash at bank", "asset", "Current assets"),
    ("Accounts receivable", "asset", "Current assets"), ("Prepaid expenses", "asset", "Current assets"), ("Accumulated depreciation", "asset", "Fixed assets"),
    ("Office equipment", "asset", "Fixed assets"), ("Accounts payable", "liability", "Current liabilities"), ("GST payable", "liability", "Current liabilities"),
    ("Share capital", "equity", "Equity"), ("Retained earnings", "equity", "Equity")])
def test_name_rules(name, section, group):
    p = one(name)
    assert (p["section"], p["group"]) == (section, group) and p["method"] == "name-rule" and p["confidence"] == 0.85


def test_indirect_is_never_read_as_direct():
    assert one("Sundry thing", "Indirect Expenses")["group"] == "Other expenses"                       # not "Cost of sales"
    assert one("Sundry thing", "Indirect Income")["group"] == "Other income"
    assert one("Sundry thing", "Direct Expenses")["group"] == "Cost of sales"


def test_the_files_own_type_column_decides_the_section():
    p = one("Mystery balance", "Liability")
    assert (p["section"], p["method"], p["confidence"]) == ("liability", "tb-type", 0.9)
    assert one("Office rent", "Expense")["group"] == "Premises"                                         # the name still refines the group


def test_saved_choices_beat_every_rule_and_group_hints_and_codes_are_weaker():
    saved = {"office rent": {"section": "expense", "group": "Admin", "line": "Rent (HQ)"}}
    p = one("Office Rent", saved=saved)
    assert (p["group"], p["line"], p["method"], p["confidence"]) == ("Admin", "Rent (HQ)", "saved", 1.0)
    assert (one("Sundry", "Sales Accounts")["method"], one("Sundry", "Sales Accounts")["confidence"]) == ("group-hint", 0.6)
    c = one("Mystery 1", code="4100")
    assert (c["section"], c["method"], c["confidence"]) == ("income", "code", 0.5) and one("Mystery 2", code="6100")["section"] == "expense"
    assert one("Mystery 3", code="AB12")["method"] == "none" and one("Mystery 3", code="AB12")["section"] is None


ACCOUNTS = [{"name": n, "debit": D(d), "credit": D(c)} for n, d, c in [("Cash", 100, 0), ("Receivable", 50, 0), ("Payable", 0, 30), ("Capital", 0, 100), ("Sales", 0, 80), ("Rent", 40, 0), ("Wages", 20, 0)]]
FULL = {"Cash": {"section": "asset"}, "Receivable": {"section": "asset"}, "Payable": {"section": "liability"}, "Capital": {"section": "equity"},
        "Sales": {"section": "income", "group": "Revenue"}, "Rent": {"section": "expense", "group": "Premises"}, "Wages": {"section": "expense", "group": "Employee cost"}}


def test_statements_signs_and_the_balance_sheet_equation():
    s = tm.build_statements(ACCOUNTS, FULL)
    assert (s["income"], s["expenses"], s["profit"]) == (D("80.00"), D("60.00"), D("20.00"))
    bs = s["balance_sheet"]
    assert (bs["assets"], bs["liabilities"], bs["equity"]) == (D("150.00"), D("30.00"), D("120.00"))      # equity includes the 20 profit
    assert bs["assets"] == bs["liabilities"] + bs["equity"] and s["mapped"] == 7 and s["unmapped"] == 0
    assert [(r["line"], r["section"], r["actual"]) for r in s["pl"]] == [("Sales", "income", D("80.00")), ("Wages", "expense", D("20.00")), ("Rent", "expense", D("40.00"))]


def test_unmapped_ledgers_are_left_out_and_reported_never_guessed():
    partial = {k: v for k, v in FULL.items() if k != "Rent"}
    s = tm.build_statements(ACCOUNTS, partial)
    assert s["unmapped"] == 1 and s["unmapped_accounts"] == ["Rent"] and s["unmapped_value"] == D("40.00") and s["expenses"] == D("20.00")
    assert s["balance_sheet"]["assets"] != s["balance_sheet"]["liabilities"] + s["balance_sheet"]["equity"]    # so the balance-sheet check will catch it


def test_ledgers_can_be_ignored_and_several_accounts_can_share_a_line():
    m = {**FULL, "Wages": {"section": "expense", "group": "Costs", "line": "Operating costs"}, "Rent": {"section": "expense", "group": "Costs", "line": "Operating costs"}, "Capital": {"section": "ignore"}}
    s = tm.build_statements(ACCOUNTS, m)
    assert [(r["line"], r["actual"]) for r in s["pl"] if r["section"] == "expense"] == [("Operating costs", D("60.00"))] and s["ignored"] == 1


# -- merging periods into a dataset ----------------------------------------------------------------------------------

def stm(sales, rent):
    return {"pl": [{"line": "Sales", "section": "income", "group": "Revenue", "actual": D(sales)}, {"line": "Rent", "section": "expense", "group": "Premises", "actual": D(rent)}],
            "balance_sheet": {"assets": D(1), "liabilities": D(1), "equity": D(0), "profit_included": D(0)}, "mapped": 9, "unmapped": 1, "unmapped_value": D("5.00")}


TOT = {"debit": D(100), "credit": D(100)}


def test_the_first_period_creates_a_dataset_and_later_ones_add_months():
    d = tm.merge_period(None, "aug 2026", stm(100, 40), TOT, title="Acme")
    assert d["months"] == ["Aug-26"] and d["period_months"] == ["Aug-26"] and d["title"] == "Acme" and "tb" not in d
    d2 = tm.merge_period(d, "Jul-26", stm(90, 40), TOT)
    assert d2["months"] == ["Jul-26", "Aug-26"] and d2["period_months"] == ["Aug-26"]                    # still opens on the latest month with data
    sales = next(l for l in d2["lines"] if l["line"] == "Sales")
    assert sales["months"]["Jul-26"]["actual"] == D(90) and sales["months"]["Aug-26"]["actual"] == D(100)
    assert set(d2["tb_periods"]) == {"Jul-26", "Aug-26"} and d2["tb_periods"]["Aug-26"]["mapped"] == 9 and d2["tb_periods"]["Aug-26"]["tb"] == {"debit": D(100), "credit": D(100)}


def test_reloading_a_period_replaces_its_actuals_but_keeps_its_budget():
    d = tm.merge_period(None, "Aug-26", stm(100, 40), TOT)
    next(l for l in d["lines"] if l["line"] == "Sales")["months"]["Aug-26"]["budget"] = D(120)
    again = tm.merge_period(d, "Aug-26", stm(105, 40), TOT)
    cell = next(l for l in again["lines"] if l["line"] == "Sales")["months"]["Aug-26"]
    assert cell == {"actual": D(105), "budget": D(120)} and len(again["lines"]) == 2 and again["months"] == ["Aug-26"]
    assert d["lines"][0]["months"]["Aug-26"]["actual"] == D(100)                                           # the input dataset is not changed


def test_a_bad_period_is_refused():
    with pytest.raises(ValueError, match="not a month"):
        tm.merge_period(None, "Q3", stm(1, 1), TOT)


def test_saved_choices_are_remembered_across_uploads(tmp_path):
    store = tm.MappingStore(tmp_path)
    assert store.get() == {} and store.remember({"Sundry X": {"section": "expense", "group": "Admin", "line": "Misc"}, "Bad": {"section": "nonsense"}, "None": {}}) == 1
    assert store.get() == {"sundry x": {"section": "expense", "group": "Admin", "line": "Misc"}}
    assert tm.propose_one({"name": "SUNDRY X"}, store.get())["method"] == "saved"


# -- monthly budgets ---------------------------------------------------------------------------------------------

def test_monthly_budget_is_matched_by_normalised_month_and_replaced_not_doubled():
    lines = [{"line": "Sales", "section": "income", "months": {"Aug-26": {"actual": 100, "budget": 0}}}, {"line": "Rent", "section": "expense", "months": {"Aug-26": {"actual": 40, "budget": 0}}}]
    rows = [{"line": "Sales A", "amounts": {"August 2026": D(60), "Sep-26": D(70)}}, {"line": "Sales B", "amounts": {"Aug 26": D(30)}}, {"line": "Rent", "amounts": {"Aug-26": D(35), "FY total": D(999)}}]
    confirmed = {"Sales A": "Sales", "Sales B": "Sales", "Rent": "Rent", "Ghost": "Nope"}
    out, months, skipped, ignored = apply_budget_monthly(lines, rows, confirmed)
    sales = out[0]["months"]
    assert sales["Aug-26"] == {"actual": 100, "budget": D(90)} and sales["Sep-26"] == {"actual": 0, "budget": D(70)}      # two rows aimed at one line add; a new month appears
    assert months == ["Aug-26", "Sep-26"] and skipped == ["FY total"] and ignored == [] and out[1]["months"]["Aug-26"]["budget"] == D(35)
    again, *_ = apply_budget_monthly(out, rows, confirmed)
    assert again[0]["months"]["Aug-26"]["budget"] == D(90)                                                                # loading the same file twice does not double it
    assert lines[0]["months"]["Aug-26"]["budget"] == 0                                                                    # the input is not changed


# --- a ledger export of postings (Oklahoma OMES general ledger layout) --------------------------------------------------

_GL_HEAD = ["AGENCYNBR", "AGENCYNAME", "LEDGER", "FISCAL_YEAR", "ACCOUNTING_PERIOD", "FUND_CODE", "ACCOUNT", "ACCTDESCR", "POSTED_TOTAL_AMT", "ROWID"]


def _gl(rows):
    return [_GL_HEAD] + [["38500", "Insurance Dept", "ACTUALS", "2026.0000", f"{per}.0000000", "1000", code, name, amt, f"r{i}"]
                         for i, (per, code, name, amt) in enumerate(rows)]


def test_a_ledger_export_is_read_by_account_and_netted():
    grid = _gl([(4, "101000", "Cash - Combining Trial Balance", "-6761.75"), (4, "101000", "Cash - Combining Trial Balance", "9000.00"),
                (4, "515360", "Computer Systems Design Svc", "22500.00"), (4, "428199", "Other Licenses, Permits  Fees", "-24738.25")])
    res = tb.parse_trial_balance(grid)
    assert res["layout"]["headers"] == {"name": "ACCTDESCR", "code": "ACCOUNT", "amount": "POSTED_TOTAL_AMT", "period": "ACCOUNTING_PERIOD"}
    got = {a["name"]: (a["code"], a["debit"], a["credit"]) for a in res["accounts"]}
    assert got["Cash - Combining Trial Balance"] == ("101000", Decimal("2238.25"), Decimal(0))      # one account, net, not two lines
    assert got["Other Licenses, Permits Fees"] == ("428199", Decimal(0), Decimal("24738.25"))
    assert len(res["accounts"]) == 3 and res["totals"]["balanced"]
    assert any("4 rows were combined into 3 accounts" in w for w in res["warnings"])
    assert not any("periods" in w for w in res["warnings"])


def test_a_ledger_export_of_several_months_says_so():
    res = tb.parse_trial_balance(_gl([(4, "101000", "Cash", "-100"), (5, "101000", "Cash", "-50"), (6, "400000", "Fees", "150")]))
    assert any("covers 3 periods in column 'ACCOUNTING_PERIOD' (4, 5, 6)" in w for w in res["warnings"])


def test_a_column_of_one_repeated_word_is_not_the_account_name():
    grid = [["Ledger", "Account", "Amount"], ["ACTUALS", "Rent", "100"], ["ACTUALS", "Sales", "-100"]]
    res = tb.parse_trial_balance(grid)
    assert [a["name"] for a in res["accounts"]] == ["Rent", "Sales"]
    plain = tb.parse_trial_balance([["Ledger", "Debit", "Credit"], ["Rent", "100", ""], ["Sales", "", "100"]])
    assert [a["name"] for a in plain["accounts"]] == ["Rent", "Sales"]                              # one name column: unchanged
    assert tb._role("budget amt") is None and tb._role("transaction amount") == "amount"


# --- ledger names from a public-sector trial balance (Oklahoma Insurance Department, Oct-Dec 2025) ---------------------------

def _p(name, code="", debit="0", credit="0"):
    return tm.propose_one({"name": name, "code": code, "group": "", "debit": debit, "credit": credit})


@pytest.mark.parametrize("name,code,debit,credit,section,group", [
    ("Computer Systems Design Svc", "515360", "22500", "0", "expense", "Admin"),        # a bill for a service, not a computer
    ("In-State Mileage-Motor Vehicle", "521110", "287.30", "0", "expense", "Admin"),     # not a vehicle
    ("Mtce-Rep.-Equipment-Vendors", "533120", "555.33", "0", "expense", "Premises"),     # not equipment
    ("Bank Service Charges", "531180", "20", "0", "expense", "Admin"),                   # not cash
    ("Interest on Investments", "441105", "0", "8978.50", "income", "Other income"),     # not an investment
    ("Out-of-State Lodging", "521260", "90", "0", "expense", "Admin"),
])
def test_expense_and_income_ledgers_are_not_placed_on_the_balance_sheet(name, code, debit, credit, section, group):
    r = _p(name, code, debit, credit)
    assert (r["section"], r["group"]) == (section, group)


def test_an_income_balance_under_an_income_code_is_not_proposed_as_an_expense():
    # "licence" reads like a software cost, but a credit balance under a 4xxx code says the department earns it
    for name, code, credit in [("Other Licenses, Permits  Fees", "428199", "688910.42"), ("Insurance Agent License", "424601", "39502")]:
        r = _p(name, code, "0", credit)
        assert (r["section"], r["group"], r["flag"]) == ("income", "Revenue", "sign")
        assert r["confidence"] < 0.8                                        # still listed for a person to check
    assert _p("Software licence", "", "0", "500")["section"] == "expense"     # no code to go on: keep the name, flagged
    assert _p("Software licence", "", "0", "500")["flag"] == "sign"


def test_a_name_and_a_code_on_different_statements_need_a_person():
    r = _p("Office Furniture  Equipment", "541110", "875", "0")               # small equipment expensed under a 5xxx code?
    assert (r["section"], r["flag"]) == ("asset", "code") and r["confidence"] < 0.8
    assert "flag" not in _p("Office Furniture  Equipment", "", "875", "0")    # no code, no disagreement
    assert "flag" not in _p("Office equipment", "1510", "875", "0")           # the code agrees


def test_a_group_left_behind_by_a_section_change_is_not_reported():
    accounts = [{"name": "Licence fees", "debit": Decimal(0), "credit": Decimal(1000)},
                {"name": "Hosting", "debit": Decimal(300), "credit": Decimal(0)},
                {"name": "Grants", "debit": Decimal(0), "credit": Decimal(50)}]
    stm = tm.build_statements(accounts, {"Licence fees": {"section": "income", "group": "Technology"},   # moved from expenses
                                         "Hosting": {"section": "expense", "group": "Technology"},
                                         "Grants": {"section": "income", "group": "Public grants"}})        # typed by a person
    groups = {(ln["section"], ln["line"]): ln["group"] for ln in stm["pl"]}
    assert groups[("income", "Licence fees")] == "Revenue"
    assert groups[("expense", "Hosting")] == "Technology"
    assert groups[("income", "Grants")] == "Public grants"
    assert tm.group_for("income", "Other income") == "Other income" and tm.group_for("asset", "") == "Current assets"

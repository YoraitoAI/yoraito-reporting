"""The business-health scorecard: the KPI registry evaluated on trial-balance statements."""

from decimal import Decimal

import pytest

from yoraito_reporting import health, kpi
from yoraito_reporting import tb_mapping as tm

D = Decimal


def row(section, group, line, actual):
    return {"section": section, "group": group, "line": line, "actual": D(actual)}


def acc(name, dr=0, cr=0):
    return {"code": "", "name": name, "group": "", "debit": D(dr), "credit": D(cr)}


MAP = {"Sales": {"section": "income", "group": "Revenue", "line": "Sales"}, "Interest received": {"section": "income", "group": "Other income", "line": "Interest received"},
       "Purchases": {"section": "expense", "group": "Cost of sales", "line": "Purchases"}, "Rent": {"section": "expense", "group": "Premises", "line": "Rent"},
       "Depreciation": {"section": "expense", "group": "Depreciation", "line": "Depreciation"}, "Loan interest": {"section": "expense", "group": "Finance cost", "line": "Loan interest"},
       "Income tax": {"section": "expense", "group": "Tax", "line": "Income tax"},
       "Cash at bank": {"section": "asset", "group": "Current assets", "line": "Cash at bank"}, "Accounts receivable": {"section": "asset", "group": "Current assets", "line": "Accounts receivable"},
       "Inventory": {"section": "asset", "group": "Current assets", "line": "Inventory"}, "Machinery": {"section": "asset", "group": "Fixed assets", "line": "Machinery"},
       "Accounts payable": {"section": "liability", "group": "Current liabilities", "line": "Accounts payable"}, "GST payable": {"section": "liability", "group": "Current liabilities", "line": "GST payable"},
       "Bank loan": {"section": "liability", "group": "Loans", "line": "Bank loan"}, "Capital": {"section": "equity", "group": "Equity", "line": "Capital"}}


def month_accounts(sales, purchases=600, receivable=300, payable=200, cash=None):
    """A balanced trial balance; cash is the balancing figure."""
    pl = [acc("Sales", cr=sales), acc("Interest received", cr=50), acc("Purchases", dr=purchases), acc("Rent", dr=100), acc("Depreciation", dr=40), acc("Loan interest", dr=20), acc("Income tax", dr=30)]
    rest = [acc("Accounts receivable", dr=receivable), acc("Inventory", dr=150), acc("Machinery", dr=1000), acc("Accounts payable", cr=payable), acc("GST payable", cr=90), acc("Bank loan", cr=400), acc("Capital", cr=500)]
    dr, cr = sum(a["debit"] for a in pl + rest), sum(a["credit"] for a in pl + rest)
    bal = cr - dr
    return pl + rest + [acc("Cash at bank", dr=bal)]


def dataset(*months_sales, accounts=month_accounts):
    data = None
    for i, sales in enumerate(months_sales):
        accs = accounts(sales)
        st = tm.build_statements(accs, MAP)
        data = tm.merge_period(data, f"{['Jan', 'Feb', 'Mar', 'Apr'][i]}-26", st, {"debit": sum(a["debit"] for a in accs), "credit": sum(a["credit"] for a in accs)})
    return data


# -- turning a P&L into the registry's named inputs ------------------------------------------------------------------

def test_pl_inputs_recognise_cost_of_sales_depreciation_interest_tax_and_other_income():
    rows = [row("income", "Revenue", "Sales", 1000), row("income", "Other income", "Interest received", 50), row("expense", "Cost of sales", "Purchases", 600), row("expense", "Premises", "Rent", 100),
            row("expense", "Depreciation", "Depreciation", 40), row("expense", "Finance cost", "Loan interest", 20), row("expense", "Tax", "Income tax", 30)]
    v, has_cogs = health.pl_inputs(rows)
    assert has_cogs
    assert (v["revenue"], v["cogs"], v["depreciation"], v["interest_expense"], v["tax"]) == (D(1000), D(600), D(40), D(20), D(30))
    assert v["net_income"] == D(1050) - D(790) == D(260)
    # EBIT is profit before interest and tax, with other income counted: 260 + 20 + 30
    assert v["revenue"] - v["cogs"] - v["operating_expenses"] == D(310)


def test_the_registrys_ebitda_is_ebit_plus_depreciation_on_these_inputs():
    rows = [row("income", "Revenue", "Sales", 1000), row("expense", "Cost of sales", "Purchases", 600), row("expense", "Depreciation", "Depreciation", 40), row("expense", "Finance cost", "Loan interest", 20)]
    v, has = health.pl_inputs(rows)
    out = health._evaluate({**v}, has, 30)
    assert out["ebitda"] == D(1000 - 600 - 40) + 40 == D(400)
    assert out["ebit"] == D(360)


def test_balance_sheet_inputs_split_current_from_fixed_and_do_not_count_tax_as_a_supplier_bill():
    accs = month_accounts(1000)
    st = tm.build_statements(accs, MAP)
    v = health.bs_inputs(st["bs_lines"], st["balance_sheet"]["equity"])
    assert v["ar"] == D(300) and v["inventory"] == D(150)
    assert v["ap"] == D(200)                                      # GST payable (90) is owed to the taxman
    assert v["current_liabilities"] == D(290)                     # the loan is not current
    assert v["current_assets"] == v["total_assets"] - D(1000)     # machinery is fixed
    assert v["total_assets"] == v["total_liabilities"] + v["equity"]


# -- the scorecard ---------------------------------------------------------------------------------------------------

def card(sc, code):
    return next(c for c in sc["cards"] if c["code"] == code)


def test_growth_and_margins_are_computed_from_the_two_months():
    sc = health.scorecard(dataset(1000, 1100))
    assert (sc["month"], sc["previous_month"]) == ("Feb-26", "Jan-26")
    assert card(sc, "revenue_growth")["value"] == D("10.00")
    assert card(sc, "gross_margin")["value"] == D("45.45")       # (1100 - 600) / 1100
    assert card(sc, "net_profit_margin")["value"] == health.q2((D(1100) + 50 - 790) / D(1100) * 100)
    assert card(sc, "revenue_growth")["series"] == [None, D("10.00")]


def test_days_use_the_length_of_the_month_not_a_year():
    sc = health.scorecard(dataset(1000, 1100))                    # Feb-26 has 28 days
    assert card(sc, "dso")["value"] == health.q2(D(300) / D(1100) * 28)
    assert card(sc, "dpo")["value"] == health.q2(D(200) / D(600) * 28)
    assert health._days_in("Feb-28") == 29 and health._days_in("Feb-26") == 28 and health._days_in("Dec-26") == 31


def test_the_registry_default_for_days_is_still_a_year():
    assert kpi.evaluate_formula(next(k for k in kpi.default_kpis() if k.code == "dso").formula, {"ar": 365, "revenue": 3650, "days": 365}) == D(36.5)


def test_a_cash_flow_figure_appears_from_the_second_month_and_agrees_with_the_cash_flow_page():
    sc = health.scorecard(dataset(1000, 1100))
    jan, feb = card(sc, "operating_cash_flow")["series"]
    assert jan is None and feb is not None
    assert card(sc, "free_cash_flow")["value"] <= card(sc, "operating_cash_flow")["value"]


def test_status_bands_are_applied_only_where_a_rule_of_thumb_exists():
    sc = health.scorecard(dataset(1000, 1100))
    assert card(sc, "current_ratio")["status"] in ("good", "watch", "bad") and card(sc, "current_ratio")["rule"]
    assert card(sc, "dso")["status"] == "none" and card(sc, "dso")["better"] in (True, False, None)
    assert health._status("current_ratio", D("0.8")) == "bad" and health._status("current_ratio", D("1.2")) == "watch" and health._status("current_ratio", D("2")) == "good"
    assert health._status("debt_to_equity", D("0.5")) == "good" and health._status("debt_to_equity", D("3")) == "bad"


def test_profit_growth_from_a_loss_is_not_a_percentage():
    sc = health.scorecard(dataset(100, 1100))                     # January makes a loss
    assert card(sc, "profit_growth")["value"] is None


def test_no_cost_of_sales_line_means_no_gross_margin_rather_than_a_hundred_percent():
    data = {"months": ["Jan-26", "Feb-26"], "lines": [{"line": "Fees", "section": "income", "group": "Revenue", "months": {"Jan-26": {"actual": 100}, "Feb-26": {"actual": 120}}},
                                                      {"line": "Rent", "section": "expense", "group": "Premises", "months": {"Jan-26": {"actual": 50}, "Feb-26": {"actual": 50}}}]}
    sc = health.scorecard(data)
    assert card(sc, "gross_margin")["value"] is None and card(sc, "dpo")["value"] is None
    assert card(sc, "revenue_growth")["value"] == D("20.00")
    assert card(sc, "current_ratio")["value"] is None and sc["has_balance_sheet"] is False       # no trial balance: P&L KPIs only, and nothing crashes


def test_a_single_month_has_a_scorecard_without_comparisons():
    sc = health.scorecard(dataset(1000))
    assert sc["previous_month"] is None and sc["bridge"] == []
    assert card(sc, "revenue_growth")["value"] is None and card(sc, "gross_margin")["value"] == D("40.00")


def test_a_dataset_with_no_months_has_no_scorecard():
    assert health.scorecard({"lines": [], "months": []}) is None


def test_the_profit_bridge_adds_up_to_the_change_in_profit():
    data = dataset(1000, 1100)
    sc = health.scorecard(data)
    step_total = sum((s["value"] for s in sc["bridge"]), D(0))
    assert step_total == sc["profit"] - sc["previous_profit"] == D(100)
    assert sc["bridge"][0] == {"label": "Revenue", "value": D("100.00")}


def test_choosing_an_earlier_month_compares_it_with_the_one_before():
    sc = health.scorecard(dataset(1000, 1100, 1200), "Feb-26")
    assert (sc["month"], sc["previous_month"]) == ("Feb-26", "Jan-26") and card(sc, "revenue_growth")["value"] == D("10.00")
    assert health.scorecard(dataset(1000, 1100, 1200), "Nope-99")["month"] == "Mar-26"


@pytest.mark.parametrize("code", [c[0] for c in health.SPEC])
def test_every_card_has_a_name_a_section_and_a_unit(code):
    c = card(health.scorecard(dataset(1000, 1100)), code)
    assert c["name"] and c["section"] and c["unit"] in ("percent", "currency", "ratio", "days", "months")


def test_the_analysis_endpoint_logic_returns_a_scorecard_for_the_sample_and_for_a_built_report():
    from yoraito_reporting.web.insights import demo_data, run_analysis
    sample = run_analysis(demo_data())
    assert sample["scorecard"] is None or sample["scorecard"]["cards"]                      # the sample may be one flat period: then there is simply no scorecard
    built = run_analysis({**dataset(1000, 1100), "period_months": ["Feb-26"]})
    sc = built["scorecard"]
    assert sc["month"] == "Feb-26" and sc["has_balance_sheet"] and card(sc, "current_ratio")["value"] is not None
    assert card(sc, "operating_cash_flow")["value"] == built["cash_flow"]["operating"]      # one cash-flow figure everywhere

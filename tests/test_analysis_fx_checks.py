"""Analysis helpers, the volume/FX split, reliability checks and the narrative."""

import random
from decimal import Decimal

import pytest

from yoraito_reporting import analysis, checks, executive_summary, revenue_fx
from yoraito_reporting.budget import budget_vs_actual
from yoraito_reporting.executive_summary import format_amount, narrative

D = Decimal


# -- analysis ----------------------------------------------------------------------------------------------------

LINES = [
    {"line": "Sales", "section": "income", "group": "Revenue", "actual": 1000, "budget": 900},
    {"line": "Salaries", "section": "expense", "group": "People", "actual": 400, "budget": 380},
    {"line": "Bonus", "section": "expense", "group": "People", "actual": 150, "budget": 100},
    {"line": "Ads", "section": "expense", "group": "Marketing", "actual": 100, "budget": 140},
]


def test_pct_of_revenue():
    rows = {r["line"]: r for r in analysis.pct_of_revenue(LINES)}
    assert rows["Sales"]["pct_of_revenue"] == D("100.00") and rows["Salaries"]["pct_of_revenue"] == D("40.00") and rows["Ads"]["pct_of_revenue"] == D("10.00")


def test_a_zero_revenue_month_still_lists_every_line():
    zero = [dict(l, actual=0 if l["section"] == "income" else l["actual"]) for l in LINES]
    rows = analysis.pct_of_revenue(zero)
    assert len(rows) == 4 and all(r["pct_of_revenue"] is None for r in rows)
    assert analysis.pct_of_revenue(LINES, base=D(2000))[1]["pct_of_revenue"] == D("20.00")


def test_mom_deltas():
    out = analysis.mom_deltas({"Sales": [100, 110, 99], "New": [0, 5, 5]}, ["Jan", "Feb", "Mar"])
    sales = {d["month"]: d for d in out[0]["deltas"]}
    assert sales["Feb"]["delta"] == D("10.00") and sales["Feb"]["pct"] == D("10.00") and sales["Mar"]["delta"] == D("-11.00")
    assert out[1]["deltas"][0]["pct"] is None                       # no percentage off a zero base


def test_run_rate():
    r = analysis.run_rate(D(600), 4)
    assert r["monthly_run_rate"] == D("150.00") and r["annualised"] == D("1800.00")
    with pytest.raises(ValueError):
        analysis.run_rate(D(1), 0)


def test_drivers_by_group_are_ranked_by_profit_impact():
    groups = analysis.drivers_by_group(LINES)
    assert [g["group"] for g in groups] == ["Revenue", "People", "Marketing"]       # +100, -70, +40
    people = groups[1]
    assert people["profit_impact"] == D("-70.00") and people["variance"] == D("70.00")
    assert [d["line"] for d in people["drivers"]] == ["Bonus", "Salaries"] and people["drivers"][0]["profit_impact"] == D("-50.00")
    assert groups[2]["profit_impact"] == D("40.00")


def test_quarter_total():
    lines = [{"line": "S", "section": "income", "months": {"Jan": {"actual": 5}, "Feb": {"actual": 7}, "Apr": {"actual": 100}}},
             {"line": "C", "section": "expense", "months": {"Jan": {"actual": 2}, "Mar": {"actual": 3}}}]
    q = analysis.quarter_total(lines, ["Jan", "Feb", "Mar"])
    assert q["income"] == D("12.00") and q["expenses"] == D("5.00") and q["net"] == D("7.00") and q["lines"] == {"S": D("12.00"), "C": D("5.00")}


def test_monthly_trend_sums_each_month_and_treats_gaps_as_zero():
    lines = [{"line": "S", "section": "income", "months": {"Jan": {"actual": 100, "budget": 90}, "Feb": {"actual": 120, "budget": 90}}},
             {"line": "C", "section": "expense", "months": {"Jan": {"actual": 40, "budget": 50}}},
             {"line": "No months", "section": "income"}]
    t = {x["month"]: x for x in analysis.monthly_trend(lines, ["Jan", "Feb", "Mar"])}
    assert t["Jan"]["net_actual"] == D("60.00") and t["Jan"]["net_budget"] == D("40.00") and t["Jan"]["income_actual"] == D("100.00")
    assert t["Feb"]["net_actual"] == D("120.00") and t["Feb"]["expenses_actual"] == D("0.00")
    assert t["Mar"]["net_actual"] == D("0.00")                                                  # a month nobody reported
    assert analysis.monthly_trend([], ["Jan"])[0]["net_actual"] == 0


def test_line_months_gives_variance_and_profit_impact_per_month():
    lines = [{"line": "Ads", "section": "expense", "months": {"Jan": {"actual": 130, "budget": 100}}},
             {"line": "Sales", "section": "income", "months": {"Jan": {"actual": 80, "budget": 100}}}, {"line": "Flat", "section": "income"}]
    out = analysis.line_months(lines, ["Jan"])
    assert set(out) == {"Ads", "Sales"}                                                         # lines without monthly figures are left out
    assert out["Ads"][0]["variance"] == D("30.00") and out["Ads"][0]["profit_impact"] == D("-30.00")      # over budget on a cost hurts
    assert out["Sales"][0]["variance"] == D("-20.00") and out["Sales"][0]["profit_impact"] == D("-20.00")  # under budget on income hurts


# -- volume vs FX ------------------------------------------------------------------------------------------------

def test_known_split():
    line = revenue_fx.make_line({"name": "EU", "budget_foreign": 40000, "actual_foreign": 44500, "budget_rate": "1.08", "actual_rate": "1.12"})
    assert line.total_variance == D("6640.0000") and line.volume_variance == D("4860.0000") and line.fx_variance == D("1780.0000")


def test_volume_plus_fx_always_equals_total():
    # money has finite decimals (cents, rates to 4 places), so the arithmetic is exact and the identity holds exactly
    rnd = random.Random(7)
    for _ in range(500):
        l = revenue_fx.FxLine("x", D(rnd.randint(0, 10**9)) / 100, D(rnd.randint(0, 10**9)) / 100,
                              D(rnd.randint(1, 50000)) / 10000, D(rnd.randint(1, 50000)) / 10000)
        assert l.volume_variance + l.fx_variance == l.total_variance


def test_defaults_and_validation():
    l = revenue_fx.make_line({"name": "n", "budget_foreign": 100, "actual_foreign": 120}, D("1.5"))
    assert l.budget_rate == D("1.5") and l.actual_rate == D("1.5") and l.fx_variance == 0          # no movement unless stated
    for bad in ({"budget_rate": 0}, {"budget_rate": -1}, {"budget_rate": 1, "actual_rate": 0}):
        with pytest.raises(ValueError, match="greater than zero"):
            revenue_fx.make_line({"name": "n", "budget_foreign": 1, "actual_foreign": 1, **bad})
    with pytest.raises(ValueError):
        revenue_fx.make_line({"name": "n", "budget_foreign": 1, "actual_foreign": 1})              # no rate anywhere


def test_totals_and_fx_share_when_effects_offset():
    r = revenue_fx.fx_decomposition([
        {"name": "A", "budget_foreign": 100, "actual_foreign": 100, "budget_rate": 1, "actual_rate": 2},      # all FX: +100
        {"name": "B", "budget_foreign": 200, "actual_foreign": 100, "budget_rate": 1, "actual_rate": 1}])    # all volume: -100
    t = r["total"]
    assert t["total_variance"] == 0 and t["fx_variance"] == D("100.00") and t["volume_variance"] == D("-100.00")
    assert t["fx_share_pct"] == D("50.00")                                       # offsetting effects are still visible
    assert revenue_fx.fx_decomposition([])["total"]["fx_share_pct"] == 0


# -- reliability checks ------------------------------------------------------------------------------------------

def test_trial_balance_and_tolerance():
    assert checks.trial_balance_balances(100, 100)["status"] == "pass"
    assert checks.trial_balance_balances("100.00", "100.40")["status"] == "pass"            # within the 0.50 default
    bad = checks.trial_balance_balances(100, 105)
    assert bad["status"] == "fail" and bad["severity"] == "critical" and bad["values"]["gap"] == D("5.00")


def test_balance_sheet_equation():
    assert checks.balance_sheet_equation(500, 300, 200)["status"] == "pass"
    assert checks.balance_sheet_equation(500, 300, 100)["severity"] == "critical"


def test_profit_and_pat_tieouts():
    assert checks.profit_tieout(D(1000), D(600), 400)["status"] == "pass"
    assert checks.profit_tieout(D(1000), D(600), 350)["status"] == "fail"
    assert checks.pat_tieout(400, 100, 300)["status"] == "pass" and checks.pat_tieout(400, 100, 290)["status"] == "fail"


@pytest.mark.parametrize("unmapped, status, severity", [(1, "pass", "info"), (2, "warn", "warning"), (4, "fail", "critical")])
def test_unmapped_ratio_thresholds(unmapped, status, severity):
    r = checks.unmapped_ratio(10 - unmapped, unmapped)              # 10%, 20%, 40% of ten accounts
    assert (r["status"], r["severity"]) == (status, severity)


def test_negative_and_duplicate_lines():
    assert checks.negative_lines([{"line": "a", "actual": 5}])["status"] == "pass"
    assert checks.negative_lines([{"line": "Refunds", "actual": -5}])["values"]["lines"] == ["Refunds"]
    dup = checks.duplicate_lines([{"line": "Rent", "section": "expense"}, {"line": " rent ", "section": "expense"}, {"line": "Rent", "section": "income"}])
    assert dup["status"] == "warn" and dup["values"]["lines"] == ["rent"]          # the same name in another section is fine


def test_budget_coverage():
    ok = checks.budget_coverage([{"line": f"l{i}", "actual": 1, "budget": 1} for i in range(9)] + [{"line": "x", "actual": 1, "budget": 0}])
    assert ok["status"] == "pass"                                                 # 10% unbudgeted
    bad = checks.budget_coverage([{"line": "a", "actual": 1, "budget": 0}, {"line": "b", "actual": 1, "budget": 0}, {"line": "c", "actual": 1, "budget": 1}])
    assert bad["status"] == "warn" and bad["values"]["missing"] == ["a", "b"]
    assert checks.budget_coverage([{"line": "idle", "actual": 0, "budget": 0}])["status"] == "pass"


def test_mom_spikes_use_a_size_floor():
    series = {"Travel": [100, 400], "Tiny": [1, 5], "Steady": [100, 110]}
    assert {s["line"] for s in checks.mom_spikes(series, ["Jan", "Feb"])["values"]["spikes"]} == {"Travel", "Tiny"}
    only = checks.mom_spikes(series, ["Jan", "Feb"], factor=2, floor=50)
    assert [s["line"] for s in only["values"]["spikes"]] == ["Travel"] and only["status"] == "warn"
    assert checks.mom_spikes({"A": [0, 100]}, ["Jan", "Feb"])["status"] == "pass"   # no spike off a zero base


def test_battery_runs_only_what_it_has_data_for_and_gates_on_critical():
    empty = checks.run_battery({})
    assert empty["has_data"] is False and empty["gate_open"] is False and "No data to check" in empty["blockers"][0]
    some = checks.run_battery({"lines": LINES})
    assert {c["id"] for c in some["checks"]} == {"negative_lines", "duplicate_lines", "budget_coverage"} and some["gate_open"]
    full = checks.run_battery({"lines": LINES, "tb": {"debit": 10, "credit": 10}, "balance_sheet": {"assets": 5, "liabilities": 3, "equity": 2},
                               "reported_profit": 350, "tax": 50, "reported_pat": 300, "mapped": 9, "unmapped": 1})
    assert full["total"] == 8 and full["fail"] == 0 and full["gate_open"] is True
    broken = checks.run_battery({"lines": LINES, "tb": {"debit": 10, "credit": 12}, "reported_profit": 999})
    assert broken["critical"] == 2 and broken["gate_open"] is False and len(broken["blockers"]) == 2


def test_battery_reads_a_trial_balance_from_rows():
    rows = [{"account": "Cash", "debit": "100", "credit": 0}, {"account": "Capital", "debit": 0, "credit": "100"}]
    assert checks.run_battery({"trial_balance": rows})["gate_open"] is True
    rows[1]["credit"] = 90
    assert checks.run_battery({"trial_balance": rows})["gate_open"] is False


# -- narrative ---------------------------------------------------------------------------------------------------

def test_format_amount_styles():
    assert format_amount(1234567.5) == "1,234,567.50" and format_amount(-5, "$") == "-$5.00"
    assert format_amount(12345678, "₹", "indian") == "₹1.23 Cr" and format_amount(250000, "", "indian") == "2.50 L" and format_amount(999, "", "indian") == "999.00"


def test_narrative_says_what_happened_and_names_the_drivers():
    bva = budget_vs_actual(LINES + [{"line": "Legal", "section": "expense", "group": "Admin", "actual": 30, "budget": 0}])
    text = narrative(bva, ["Aug-26"], "Demo Co", "$")
    assert "Demo Co's results for Aug-26" in text and "profit of $320.00 against a budget of $280.00, ahead of plan by $40.00" in text
    assert "Income was $1,000.00, above budget by $100.00 (+11.1%)." in text
    assert "Expenses were $680.00, over budget by $60.00" in text
    assert "Biggest drag on profit: Bonus, over budget by $50.00." in text
    assert "Biggest help to profit: Sales, above budget by $100.00." in text
    assert "1 line(s) have amounts but no budget" in text


def test_narrative_is_deterministic_and_uses_only_supplied_figures():
    bva = budget_vs_actual(LINES)
    assert narrative(bva, ["Aug"]) == narrative(bva, ["Aug"])
    text = narrative(bva, ["Aug"], fx_total={"volume_variance": "300.00", "fx_variance": "-40.00"}, cash="12000", symbol="$")
    assert "$300.00 is volume and -$40.00 is the exchange rate" in text and "Cash at period end: $12,000.00." in text
    assert "Cash" not in narrative(bva, ["Aug"])                                   # no data, no sentence


def test_narrative_when_on_budget_and_for_a_profit_ahead_of_plan():
    on = budget_vs_actual([{"line": "S", "section": "income", "actual": 100, "budget": 100}, {"line": "C", "section": "expense", "actual": 40, "budget": 40}])
    text = narrative(on)
    assert "level with plan" in text and "Income was 100.00, on budget." in text and "Expenses were 40.00, on budget." in text
    ahead = budget_vs_actual([{"line": "S", "section": "income", "actual": 200, "budget": 100}])
    assert "ahead of plan by 100.00 (+100.0%)" in narrative(ahead)


def test_existing_executive_summary_is_untouched():
    assert "Net Income: 25,000.00" in executive_summary.generate({"revenue": 50000, "net_income": 25000})

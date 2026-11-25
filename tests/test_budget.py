"""Budget vs actual: meaning of a variance, drivers, period aggregation, budget-file import and matching."""

import io
from decimal import Decimal

import pytest
from openpyxl import Workbook

from yoraito_reporting import budget
from yoraito_reporting.budget import (aggregate_periods, apply_budget, budget_vs_actual, classify, parse_budget_workbook,
                                       profit_impact, propose_matches, to_decimal)

D = Decimal


@pytest.mark.parametrize("section, actual, bud, expected", [
    ("income", 110, 100, "favourable"), ("income", 90, 100, "adverse"),
    ("expense", 110, 100, "adverse"), ("expense", 90, 100, "favourable"),
    ("income", 104, 100, "on_track"), ("expense", 96, 100, "on_track"),          # within the 5% tolerance
    ("income", 105, 100, "on_track"), ("income", "105.01", 100, "favourable"),    # the boundary is inclusive
    ("expense", 50, 0, "unbudgeted"), ("income", 0, 0, "on_track"),
])
def test_classify(section, actual, bud, expected):
    assert classify(section, actual, bud) == expected


def test_classify_respects_tolerance():
    assert classify("expense", 112, 100, 10) == "adverse"
    assert classify("expense", 108, 100, 10) == "on_track"


def test_profit_impact_signs():
    assert profit_impact("income", D(10)) == 10 and profit_impact("expense", D(10)) == -10


def test_amounts_accept_strings_and_reject_junk():
    assert to_decimal("1,234.50") == D("1234.50") and to_decimal(None) == 0 and to_decimal("") == 0
    for bad in ("abc", True):
        with pytest.raises(ValueError):
            to_decimal(bad)


LINES = [
    {"line": "Sales", "section": "income", "group": "Revenue", "actual": 1200, "budget": 1000},
    {"line": "Fees", "section": "income", "group": "Revenue", "actual": 400, "budget": 500},
    {"line": "Salaries", "section": "expense", "group": "People", "actual": 600, "budget": 600},
    {"line": "Ads", "section": "expense", "group": "Marketing", "actual": 450, "budget": 300},
    {"line": "Legal", "section": "expense", "group": "Admin", "actual": 90, "budget": 0},
]


def test_budget_vs_actual_totals_net_and_counts():
    r = budget_vs_actual(LINES)
    assert r["income"]["actual"] == D("1600.00") and r["income"]["budget"] == D("1500.00") and r["income"]["variance"] == D("100.00")
    assert r["expenses"]["actual"] == D("1140.00") and r["expenses"]["budget"] == D("900.00")
    assert r["net"]["actual"] == D("460.00") and r["net"]["budget"] == D("600.00") and r["net"]["variance"] == D("-140.00")
    assert r["net"]["status"] == "adverse" and r["income"]["status"] == "favourable" and r["expenses"]["status"] == "adverse"
    assert r["counts"] == {"favourable": 1, "adverse": 2, "on_track": 1, "unbudgeted": 1}


def test_variance_pct_is_none_when_there_is_no_budget():
    rows = {x["line"]: x for x in budget_vs_actual(LINES)["rows"]}
    assert rows["Legal"]["variance_pct"] is None and rows["Sales"]["variance_pct"] == D("20.00") and rows["Fees"]["variance_pct"] == D("-20.00")


def test_drivers_are_ranked_by_effect_on_profit_not_by_sign():
    drivers = budget_vs_actual(LINES)["drivers"]
    assert [d["line"] for d in drivers[:3]] == ["Sales", "Ads", "Fees"]          # +200, -150, -100
    assert [d["profit_impact"] for d in drivers[:3]] == [D("200.00"), D("-150.00"), D("-100.00")]
    assert "Salaries" not in [d["line"] for d in drivers]                       # no variance, no driver
    assert len(budget_vs_actual(LINES, top_n=2)["drivers"]) == 2


def test_net_profit_above_budget_is_favourable():
    r = budget_vs_actual([{"line": "S", "section": "income", "actual": 200, "budget": 100}, {"line": "C", "section": "expense", "actual": 50, "budget": 50}])
    assert r["net"]["status"] == "favourable" and r["net"]["profit_impact"] == D("100.00")


def test_money_comes_back_as_exact_decimals():
    r = budget_vs_actual([{"line": "S", "section": "income", "actual": "0.1", "budget": "0.2"}])
    assert r["rows"][0]["variance"] == D("-0.10") and isinstance(r["rows"][0]["actual"], Decimal)


def test_bad_input_is_refused_with_the_line_named():
    with pytest.raises(ValueError, match="Mystery"):
        budget_vs_actual([{"line": "Mystery", "section": "assets", "actual": 1, "budget": 1}])
    with pytest.raises(ValueError, match="tolerance"):
        budget_vs_actual(LINES, tolerance_pct=-1)
    with pytest.raises(ValueError, match="actual"):
        budget_vs_actual([{"line": "x", "section": "income", "actual": "n/a", "budget": 1}])


def test_aggregate_periods_sums_chosen_months_and_treats_gaps_as_zero():
    lines = [{"line": "Sales", "section": "income", "months": {"Jan": {"actual": 10, "budget": 8}, "Feb": {"actual": 12, "budget": 8}, "Mar": {"actual": 20, "budget": 9}}},
             {"line": "New", "section": "expense", "months": {"Mar": {"actual": 5, "budget": 0}}}]
    out = {l["line"]: l for l in aggregate_periods(lines, ["Jan", "Feb"])}
    assert out["Sales"]["actual"] == 22 and out["Sales"]["budget"] == 16 and "months" not in out["Sales"]
    assert out["New"]["actual"] == 0
    assert {l["line"]: l["actual"] for l in aggregate_periods(lines, ["Jan", "Feb", "Mar"])}["Sales"] == 42


# -- budget files ------------------------------------------------------------------------------------------------

def workbook(sheets: dict[str, list[list]]) -> bytes:
    wb = Workbook()
    wb.remove(wb.active)
    for name, rows in sheets.items():
        ws = wb.create_sheet(name)
        for r in rows:
            ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


MESSY = [
    ["Acme Ltd"], ["Monthly Budget FY 2026-27"], [],
    ["Code", "Line item", "Apr-26", "May-26", "FY25 Actuals"],
    [None, "▶ REVENUE"],
    [10000, "Product sales", 1000, 1100, 9999],
    [10001, "Services", 500, 500, 9999],
    [None, "▶ PAYROLL"],
    [20000, "Salaries", -800, -800, 9999],                                  # costs entered as negatives
    [20001, "Bonus", 100, None, 9999],
    ["Sub total", "Payroll subtotal", 900, 800, 9999],                      # an aggregate: must be skipped
    [20002, "Marketing", 50, 50, 9999], [20003, "Marketing", 25, 25, 9999],  # one description over two codes
    [None, "▶ CAPITAL EXPENDITURE"],
    [30000, "New server", 5000, 5000, 9999],                                # beyond the P&L: must stop here
]


def test_parse_finds_the_header_name_column_and_skips_noise():
    rows = {r["line"]: r["amounts"] for r in parse_budget_workbook(workbook({"Budget": MESSY}))}
    assert set(rows) == {"Product sales", "Services", "Salaries", "Bonus", "Marketing"}
    assert rows["Product sales"] == {"Apr-26": D(1000), "May-26": D(1100)}          # the FY25 column is not a month
    assert rows["Salaries"] == {"Apr-26": D(800), "May-26": D(800)}                 # negative entry normalised to a magnitude
    assert rows["Bonus"] == {"Apr-26": D(100)}                                      # blank cell: no figure, not zero
    assert rows["Marketing"] == {"Apr-26": D(75), "May-26": D(75)}                  # same description merged


def test_a_sheet_without_a_month_header_gives_nothing():
    assert parse_budget_workbook(workbook({"Notes": [["Hello"], ["no table here", 1, 2]]})) == []


def test_the_budget_sheet_beats_a_slightly_longer_actuals_sheet():
    actual = [["Item", "Apr-26"]] + [[f"Line {i}", 1] for i in range(11)]
    bud = [["Item", "Apr-26"]] + [[f"Line {i}", 2] for i in range(10)]
    rows = parse_budget_workbook(workbook({"FY25 Actual": actual, "FY27 Budget": bud}))
    assert len(rows) == 10 and rows[0]["amounts"]["Apr-26"] == 2
    # but a clearly bigger non-budget sheet still wins over a tiny sheet that merely has "budget" in its name
    small = [["Item", "Apr-26"], ["Only", 7]]
    assert len(parse_budget_workbook(workbook({"Data": actual, "Budget notes": small}))) == 11


def test_propose_matches_exact_normalized_fuzzy_none_and_shared():
    names = ["Product sales", "Salaries and wages", "Rent"]
    rows = [{"line": "Product sales"}, {"line": "product  SALES!"}, {"line": "Salaries & Wages"}, {"line": "Office coffee"}, {"line": "Salary wages"}]
    p = {x["budget_line"]: x for x in propose_matches(rows, names)}
    assert p["Product sales"]["method"] == "exact" and p["Product sales"]["confidence"] == 1.0
    assert p["product  SALES!"]["method"] == "normalized" and p["product  SALES!"]["match"] == "Product sales"
    assert p["Salaries & Wages"]["match"] == "Salaries and wages" and p["Salaries & Wages"]["method"] in ("fuzzy", "normalized")
    assert p["Office coffee"] == {"budget_line": "Office coffee", "match": None, "confidence": 0.0, "method": "none", "shared_with": []}
    assert p["Product sales"]["shared_with"] == ["product  SALES!"] and p["product  SALES!"]["shared_with"] == ["Product sales"]


def test_apply_budget_adds_rows_aimed_at_one_line_and_leaves_the_rest():
    lines = [{"line": "Sales", "section": "income", "actual": 10, "budget": 1}, {"line": "Rent", "section": "expense", "actual": 5, "budget": 7}]
    rows = [{"line": "Sales A", "amounts": {"Apr": D(100), "May": D(50)}}, {"line": "Sales B", "amounts": {"Apr": D(10)}}, {"line": "Other", "amounts": {"Apr": D(9)}}]
    out = apply_budget(lines, rows, {"Sales A": "Sales", "Sales B": "Sales"})
    assert out[0]["budget"] == D(160) and out[1]["budget"] == 7 and lines[0]["budget"] == 1          # input not mutated
    assert apply_budget(lines, rows, {"Sales A": "Sales", "Sales B": "Sales"}, months=["Apr"])[0]["budget"] == D(110)


def test_module_does_not_need_yoraito_core():
    assert not any(line.strip().startswith(("from yoraito_core", "import yoraito_core")) for line in open(budget.__file__, encoding="utf-8"))

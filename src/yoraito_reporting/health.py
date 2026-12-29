"""Business-health scorecard: the repository's KPI registry (``kpi.py``) evaluated on the trial-balance statements.

Nothing here is a new formula engine. ``kpi.default_kpis()`` already defines about fifty KPIs as plain expressions over named
inputs (``revenue``, ``cogs``, ``current_assets`` ...) and ``kpi_engine.compute_kpis`` evaluates them in ``Decimal``. What was
missing was the step in between: turning a built MIS (P&L lines with groups, balance-sheet lines, the cash flow) into those
named inputs, month by month, and presenting the answer to a reader who is not an accountant.

Inputs per month come only from what a trial balance contains. Things a trial balance cannot say (head-count, customers,
volumes) are left out, and so are the KPIs that need them: a missing figure is shown as "not available", never as zero.

Everything is ``Decimal`` and deterministic. The status colours use generic rules of thumb, stated next to each card; they
are a prompt to look, not a judgement of the business.
"""

from __future__ import annotations

import re
from decimal import Decimal
from typing import Any

from . import cashflow
from .budget import q2, to_decimal
from .kpi import KPI, default_kpis, evaluate_formula
from .trial_balance import month_key

COGS_WORDS = re.compile(r"cost of (sales|goods|revenue)|\bcogs\b|\bpurchases?\b|direct (cost|expense)", re.IGNORECASE)
DEP_WORDS = re.compile(r"deprecia|amorti[sz]", re.IGNORECASE)
INTEREST_WORDS = re.compile(r"finance (cost|charge)|interest (paid|expense|on loan)|loan interest|bank interest", re.IGNORECASE)
TAX_WORDS = re.compile(r"income tax|corporate tax|tax expense|current tax|deferred tax(?! liabilit| asset)|^tax$", re.IGNORECASE)
OTHER_INCOME_WORDS = re.compile(r"other income|indirect income|interest received|dividend income|gain (on|from)", re.IGNORECASE)
AR_WORDS = re.compile(r"receivable|debtor", re.IGNORECASE)
AP_WORDS = re.compile(r"payable|creditor", re.IGNORECASE)
NOT_TRADE_WORDS = re.compile(r"gst|vat|tax|tds|duties|salar|wage|payroll|bonus|interest|dividend|loan", re.IGNORECASE)      # payable to the taxman or staff is not a supplier bill
INVENTORY_WORDS = re.compile(r"inventory|\bstock\b", re.IGNORECASE)
ZERO = Decimal(0)

# KPIs the registry does not have. They use the same expression engine and the same inputs.
EXTRA_KPIS = [
    KPI("ebitda_margin", "EBITDA margin %", "ebitda / revenue * 100", "profitability", "percent", glossary="EBITDA as a share of revenue"),
    KPI("net_profit_margin", "Net profit margin %", "net_income / revenue * 100", "profitability", "percent", glossary="Profit after everything, as a share of revenue"),
    KPI("cash_cover", "Cash cover (months)", "cash / monthly_cash_costs", "cash", "months", glossary="How many months of running costs the cash balance would pay for"),
    KPI("opex_ratio", "Running costs % of revenue", "operating_expenses_gross / revenue * 100", "efficiency", "percent", glossary="Overheads (not cost of sales) as a share of revenue"),
]

# (code, section, shown name, unit, higher is better?)
SPEC = [
    ("revenue_growth", "Growth", "Revenue growth", "percent", True), ("profit_growth", "Growth", "Profit growth", "percent", True),
    ("gross_margin", "Profitability", "Gross margin", "percent", True), ("ebitda", "Profitability", "EBITDA", "currency", True),
    ("ebitda_margin", "Profitability", "EBITDA margin", "percent", True), ("operating_margin", "Profitability", "Operating margin (EBIT)", "percent", True),
    ("net_profit_margin", "Profitability", "Net profit margin", "percent", True), ("opex_ratio", "Profitability", "Running costs % of revenue", "percent", False),
    ("cash", "Cash and liquidity", "Cash and bank", "currency", True), ("cash_cover", "Cash and liquidity", "Cash cover (months)", "months", True),
    ("current_ratio", "Cash and liquidity", "Current ratio", "ratio", True), ("quick_ratio", "Cash and liquidity", "Quick ratio", "ratio", True),
    ("working_capital", "Cash and liquidity", "Working capital", "currency", True), ("operating_cash_flow", "Cash and liquidity", "Operating cash flow", "currency", True),
    ("free_cash_flow", "Cash and liquidity", "Free cash flow", "currency", True),
    ("dso", "Working-capital days", "Days to collect (DSO)", "days", False), ("dpo", "Working-capital days", "Days to pay suppliers (DPO)", "days", True),
    ("dio", "Working-capital days", "Days of stock (DIO)", "days", False), ("cash_conversion", "Working-capital days", "Cash conversion cycle", "days", False),
    ("debt_to_equity", "Leverage", "Liabilities to equity", "ratio", False), ("interest_coverage", "Leverage", "Interest cover", "ratio", True),
]
# Rules of thumb (green at or beyond the first figure, red beyond the second). Anything not listed is judged by its direction since last month.
BANDS = {"current_ratio": (Decimal("1.5"), Decimal("1"), True), "quick_ratio": (Decimal("1"), Decimal("0.7"), True), "cash_cover": (Decimal(3), Decimal(1), True),
         "net_profit_margin": (Decimal(10), Decimal(0), True), "debt_to_equity": (Decimal(1), Decimal(2), False), "interest_coverage": (Decimal(3), Decimal("1.5"), True),
         "revenue_growth": (Decimal(0), Decimal(-5), True)}
BAND_TEXT = {"current_ratio": "good from 1.5; weak below 1", "quick_ratio": "good from 1; weak below 0.7", "cash_cover": "good from 3 months; weak below 1",
             "net_profit_margin": "good from 10%; a loss is weak", "debt_to_equity": "good up to 1; weak above 2", "interest_coverage": "good from 3; weak below 1.5",
             "revenue_growth": "good if not falling; weak below -5%"}
NEEDS_COST_OF_SALES = ("gross_margin", "dpo", "dio", "cash_conversion", "inventory_turnover")


def tb_profit(entry: dict) -> Decimal:
    """The profit a trial balance carried in its own income and expense accounts: its equity total less the equity ledgers."""
    return cashflow.tb_profit(entry)


def _text(row: dict) -> str:
    return f"{row.get('group') or ''} {row.get('line') or ''}"


def _month_rows(data: dict, month: str) -> list[dict]:
    rows = []
    for ln in data.get("lines") or []:
        cell = (ln.get("months") or {}).get(month)
        if cell is not None:
            rows.append({"section": ln.get("section"), "group": ln.get("group"), "line": ln.get("line"), "actual": to_decimal(cell.get("actual"))})
    return rows


def pl_inputs(rows: list[dict]) -> tuple[dict[str, Decimal], bool]:
    """Named KPI inputs from one month's P&L rows, and whether any line was recognised as cost of sales."""
    income = [r for r in rows if r["section"] == "income"]
    expense = [r for r in rows if r["section"] == "expense"]
    total = lambda sel: sum((r["actual"] for r in sel), ZERO)                      # noqa: E731
    other_income = total([r for r in income if OTHER_INCOME_WORDS.search(_text(r))])
    cogs_rows = [r for r in expense if COGS_WORDS.search(_text(r))]
    dep = total([r for r in expense if DEP_WORDS.search(_text(r))])
    interest = total([r for r in expense if INTEREST_WORDS.search(_text(r))])
    tax = total([r for r in expense if TAX_WORDS.search(_text(r)) and not INTEREST_WORDS.search(_text(r))])
    cogs = total(cogs_rows)
    overheads = total(expense) - cogs - interest - tax                              # includes depreciation, as the registry's EBITDA formula expects
    revenue = total(income) - other_income
    return {"revenue": revenue, "cogs": cogs, "depreciation": dep, "amortization": ZERO, "interest_expense": interest, "tax": tax,
            "operating_expenses": overheads - other_income,                         # other income reduces what the overheads cost: EBIT then equals profit + interest + tax
            "operating_expenses_gross": overheads, "net_income": total(income) - total(expense),
            "monthly_cash_costs": cogs + overheads - dep}, bool(cogs_rows)


def bs_inputs(lines: list[dict], equity_total: Any) -> dict[str, Decimal]:
    """Named KPI inputs from a balance sheet (positive balances in each line's own direction)."""
    amt = lambda x: to_decimal(x.get("amount"))                                       # noqa: E731
    assets = [x for x in lines if x.get("section") == "asset"]
    liabs = [x for x in lines if x.get("section") == "liability"]
    cash_lines = [x for x in assets if cashflow.is_cash(x)]
    fixed = [x for x in assets if x not in cash_lines and cashflow.FIXED_WORDS.search(_text(x))]
    current_assets = [x for x in assets if x not in fixed]
    current_liabs = [x for x in liabs if not cashflow.LOAN_WORDS.search(_text(x))]
    s = lambda sel: sum((amt(x) for x in sel), ZERO)                                  # noqa: E731
    inventory = s([x for x in current_assets if INVENTORY_WORDS.search(_text(x))])
    return {"cash": s(cash_lines), "ar": s([x for x in current_assets if AR_WORDS.search(_text(x))]), "ap": s([x for x in current_liabs if AP_WORDS.search(_text(x)) and not NOT_TRADE_WORDS.search(_text(x))]),
            "inventory": inventory, "current_assets": s(current_assets), "current_liabilities": s(current_liabs), "total_assets": s(assets), "total_liabilities": s(liabs),
            "equity": to_decimal(equity_total)}


def compute_kpis(values: dict[str, Any]) -> dict[str, Decimal | None]:
    """The registry's KPIs over ``values``. (``kpi_engine.compute_kpis`` does the same loop, but importing that module pulls in ``yoraito_core``.)"""
    out: dict[str, Decimal | None] = {}
    for k in default_kpis():
        try:
            out[k.code] = evaluate_formula(k.formula, {"days": 365, **values})
        except (KeyError, ZeroDivisionError, ValueError, ArithmeticError):
            out[k.code] = None
    return out


def _evaluate(values: dict[str, Decimal], has_cost_of_sales: bool, days: int) -> dict[str, Decimal | None]:
    """Registry KPIs first, then a second pass so formulas that use other KPIs (EBIT, DSO ...) can see them, then the extras."""
    first = compute_kpis({"days": days, **values})
    carried = {k: v for k, v in first.items() if v is not None}
    pool = {"days": days, **carried, **values}                                         # a supplied input (net_income = real profit) wins over the registry's own figure of that name
    out = {k: v for k, v in compute_kpis(pool).items()}
    for extra in EXTRA_KPIS:
        try:
            out[extra.code] = evaluate_formula(extra.formula, {**pool, **{k: v for k, v in out.items() if v is not None and k not in pool}})
        except (KeyError, ZeroDivisionError, ValueError, ArithmeticError):
            out[extra.code] = None
    if not has_cost_of_sales:                                                         # no cost-of-sales line means "none was found", not "margin is 100%"
        for code in NEEDS_COST_OF_SALES:
            out[code] = None
    return out


def _round(v: Decimal | None) -> Decimal | None:
    return None if v is None else q2(v)


def _days_in(month: str) -> int:
    yy, mi = month_key(month)                                                          # (two-digit year, month index from 0)
    y = 2000 + yy
    return [31, 29 if y % 4 == 0 and (y % 100 or y % 400 == 0) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][mi]


def month_kpis(data: dict, month: str, prev_month: str | None) -> dict[str, Decimal | None]:
    """Every scorecard KPI for one month. P&L KPIs always; balance-sheet and cash KPIs when a trial balance exists for the month."""
    rows = _month_rows(data, month)
    values, has_cos = pl_inputs(rows)
    tbp = data.get("tb_periods") or {}
    cur, prev = tbp.get(month), tbp.get(prev_month) if prev_month else None
    if cur and cur.get("bs_lines"):
        values.update(bs_inputs(cur["bs_lines"], (cur.get("balance_sheet") or {}).get("equity", 0)))
        if prev and prev.get("bs_lines"):
            cf = cashflow.indirect_cash_flow(prev["bs_lines"], cur["bs_lines"], cur.get("period_profit", 0), cur.get("depreciation", 0), tb_profit(prev), tb_profit(cur))
            values["operating_cash_flow"] = cf["operating"]
            values["capex"] = max(ZERO, -cf["investing"])
    if prev_month:
        before, _ = pl_inputs(_month_rows(data, prev_month))
        if before["revenue"] > 0:
            values["prior_revenue"] = before["revenue"]
        if before["net_income"] > 0:                                                  # growth from a loss, or from nothing, is not a percentage
            values["prior_net_income"] = before["net_income"]
    out = _evaluate(values, has_cos, _days_in(month))
    if values["net_income"] <= 0:
        out["profit_growth"] = None
    return {code: _round(out.get(code)) for code, *_ in SPEC} | {"revenue": _round(values["revenue"]), "net_income": _round(values["net_income"])}


def _status(code: str, v: Decimal | None) -> str:
    band = BANDS.get(code)
    if v is None or band is None:
        return "none"
    green, red, higher = band
    if (v >= green) if higher else (v <= green):
        return "good"
    return "bad" if ((v < red) if higher else (v > red)) else "watch"


def profit_bridge(data: dict, month: str, prev_month: str) -> list[dict]:
    """Last month's profit to this month's profit, one step per P&L group: what changed profit, in money."""
    def by_group(m: str) -> dict[tuple[str, str], Decimal]:
        out: dict[tuple[str, str], Decimal] = {}
        for r in _month_rows(data, m):
            key = (r["section"], (r["group"] or ("Revenue" if r["section"] == "income" else "Other expenses")))
            out[key] = out.get(key, ZERO) + r["actual"]
        return out
    now, before = by_group(month), by_group(prev_month)
    steps = []
    for key in sorted(set(now) | set(before), key=lambda k: (k[0] != "income", k[1])):
        delta = now.get(key, ZERO) - before.get(key, ZERO)
        effect = delta if key[0] == "income" else -delta
        if effect:
            steps.append({"label": key[1], "value": q2(effect)})
    steps.sort(key=lambda s: abs(s["value"]), reverse=True)
    return steps


def scorecard(data: dict, month: str | None = None) -> dict[str, Any] | None:
    """The CEO view: this month against last month, the trend over every month, and the profit bridge. ``None`` if there is no monthly data."""
    months = sorted(data.get("months") or [], key=month_key)
    if not months:
        return None
    month = month if month in months else months[-1]
    index = months.index(month)
    prev_month = months[index - 1] if index else None
    series = {m: month_kpis(data, m, months[i - 1] if i else None) for i, m in enumerate(months)}
    now, before = series[month], series.get(prev_month) if prev_month else None
    cards = []
    for code, section, name, unit, higher in SPEC:
        v, p = now.get(code), before.get(code) if before else None
        change = None if v is None or p is None else q2(v - p)
        better = None if change is None or change == 0 else (change > 0) == higher
        kpi = next((k for k in default_kpis() if k.code == code), None) or next((k for k in EXTRA_KPIS if k.code == code), None)
        cards.append({"code": code, "section": section, "name": name, "unit": unit, "value": v, "previous": p, "change": change, "better": better,
                      "status": _status(code, v), "rule": BAND_TEXT.get(code, ""), "formula": kpi.formula if kpi else "", "meaning": kpi.glossary if kpi else "",
                      "series": [series[m].get(code) for m in months]})
    return {"month": month, "previous_month": prev_month, "months": months, "cards": cards, "bridge": profit_bridge(data, month, prev_month) if prev_month else [],
            "has_balance_sheet": bool((data.get("tb_periods") or {}).get(month, {}).get("bs_lines")), "revenue": now["revenue"], "profit": now["net_income"],
            "previous_profit": before["net_income"] if before else None}

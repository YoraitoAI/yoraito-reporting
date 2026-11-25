"""Analysis helpers a reader reaches for after the headline numbers: shares of revenue, movement, run-rate, drivers.

Ported in spirit from reedai's analysis toolkit and made generic. Everything is ``Decimal`` and deterministic.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Iterable

from .budget import EXPENSE, INCOME, _section_of, profit_impact, q2, to_decimal


def pct_of_revenue(lines: Iterable[dict], base: Decimal | None = None) -> list[dict]:
    """Each line as a share of revenue (the "common-size" view).

    ``base`` defaults to total income. A month where income is zero must still list every line: only the percentages are
    withheld (``None``), the rows are not dropped (reedai lost its whole Analysis tab to exactly that bug).
    """
    lines = list(lines)
    rev = to_decimal(base) if base is not None else sum(
        (to_decimal(ln.get("actual")) for ln in lines if _section_of(ln) == INCOME), Decimal(0))
    out = []
    for ln in lines:
        actual = to_decimal(ln.get("actual"))
        out.append({"line": ln.get("line", ""), "section": _section_of(ln), "actual": q2(actual),
                    "pct_of_revenue": q2(actual / rev * 100) if rev else None})
    return out


def mom_deltas(series: dict[str, list], months: list[str]) -> list[dict]:
    """Month-over-month change per line: ``series = {line: [value per month, in the order of months]}``."""
    out = []
    for line, values in series.items():
        vals = [to_decimal(v) for v in values]
        deltas = []
        for i in range(1, min(len(months), len(vals))):
            prev, cur = vals[i - 1], vals[i]
            deltas.append({"month": months[i], "delta": q2(cur - prev), "pct": q2((cur - prev) / abs(prev) * 100) if prev else None})
        out.append({"line": line, "deltas": deltas})
    return out


def run_rate(total_to_date: Decimal, months_elapsed: int, months_in_year: int = 12) -> dict:
    """Monthly average so far and what a full year looks like if it continues at that pace."""
    if months_elapsed <= 0:
        raise ValueError("months_elapsed must be at least 1")
    monthly = to_decimal(total_to_date) / months_elapsed
    return {"to_date": q2(to_decimal(total_to_date)), "months_elapsed": months_elapsed, "monthly_run_rate": q2(monthly),
            "annualised": q2(monthly * months_in_year)}


def drivers_by_group(lines: Iterable[dict], top_n: int = 3) -> list[dict]:
    """For each group (e.g. "Employee cost"): its total variance to budget and the lines that explain most of it.

    Lines are ranked by their effect on profit, so the biggest *problems* and the biggest *helps* both surface.
    """
    groups: dict[tuple[str, str], list[dict]] = {}
    for ln in lines:
        groups.setdefault((_section_of(ln), ln.get("group") or "Other"), []).append(ln)
    out = []
    for (section, group), members in groups.items():
        rows = []
        for m in members:
            a, b = to_decimal(m.get("actual")), to_decimal(m.get("budget"))
            rows.append({"line": m.get("line", ""), "actual": q2(a), "budget": q2(b), "variance": q2(a - b),
                         "profit_impact": q2(profit_impact(section, a - b))})
        total_a = sum((to_decimal(m.get("actual")) for m in members), Decimal(0))
        total_b = sum((to_decimal(m.get("budget")) for m in members), Decimal(0))
        rows.sort(key=lambda r: abs(r["profit_impact"]), reverse=True)
        out.append({"group": group, "section": section, "actual": q2(total_a), "budget": q2(total_b),
                    "variance": q2(total_a - total_b), "profit_impact": q2(profit_impact(section, total_a - total_b)),
                    "drivers": rows[:top_n]})
    out.sort(key=lambda g: abs(g["profit_impact"]), reverse=True)
    return out


def quarter_total(lines: Iterable[dict], quarter_months: list[str]) -> dict:
    """Actuals summed over the months of a quarter, per line, plus the total of every income and expense line."""
    per_line, income, expenses = {}, Decimal(0), Decimal(0)
    for ln in lines:
        value = sum((to_decimal(((ln.get("months") or {}).get(m) or {}).get("actual")) for m in quarter_months), Decimal(0))
        if value:
            per_line[ln.get("line", "")] = q2(value)
        if _section_of(ln) == INCOME:
            income += value
        else:
            expenses += value
    return {"months": quarter_months, "lines": per_line, "income": q2(income), "expenses": q2(expenses), "net": q2(income - expenses)}


def monthly_trend(lines: Iterable[dict], months: list[str]) -> list[dict]:
    """Income, expenses and net profit per month, actual and budget, for a trend chart.

    ``lines`` carry ``"months": {"Jun-26": {"actual": .., "budget": ..}}``; months a line has no figure for count as zero.
    """
    lines = [ln for ln in lines if ln.get("months")]
    out = []
    for m in months:
        inc_a = inc_b = exp_a = exp_b = Decimal(0)
        for ln in lines:
            cell = ln["months"].get(m) or {}
            a, b = to_decimal(cell.get("actual")), to_decimal(cell.get("budget"))
            if _section_of(ln) == INCOME:
                inc_a, inc_b = inc_a + a, inc_b + b
            else:
                exp_a, exp_b = exp_a + a, exp_b + b
        out.append({"month": m, "income_actual": q2(inc_a), "income_budget": q2(inc_b), "expenses_actual": q2(exp_a),
                    "expenses_budget": q2(exp_b), "net_actual": q2(inc_a - exp_a), "net_budget": q2(inc_b - exp_b)})
    return out


def line_months(lines: Iterable[dict], months: list[str]) -> dict[str, list[dict]]:
    """Month-by-month actual, budget and variance for every line that has monthly figures (for the line drill-down)."""
    out = {}
    for ln in lines:
        if not ln.get("months"):
            continue
        section = _section_of(ln)
        rows = []
        for m in months:
            cell = ln["months"].get(m) or {}
            a, b = to_decimal(cell.get("actual")), to_decimal(cell.get("budget"))
            rows.append({"month": m, "actual": q2(a), "budget": q2(b), "variance": q2(a - b), "profit_impact": q2(profit_impact(section, a - b))})
        out[ln.get("line", "")] = rows
    return out

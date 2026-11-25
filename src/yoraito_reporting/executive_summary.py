"""Auto-generated executive summary from financial data.

Deterministic: every number comes from the supplied data; no LLM is involved
and no figure is invented. Missing sections are omitted rather than padded.
"""

from __future__ import annotations

from decimal import Decimal


def _d(value) -> Decimal:
    if value is None:
        return Decimal(0)
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def _fmt(value) -> str:
    return f"{_d(value):,.2f}"


def generate(values: dict[str, object]) -> str:
    rev = _d(values.get("revenue"))
    cogs = _d(values.get("cogs"))
    opex = _d(values.get("operating_expenses"))
    ni = _d(values.get("net_income"))
    cash = _d(values.get("cash"))
    ca = _d(values.get("current_assets"))
    cl = _d(values.get("current_liabilities"))
    ar = _d(values.get("ar"))
    ap = _d(values.get("ap"))

    lines = ["Executive Summary", "=================", ""]
    lines.append(f"Revenue: {_fmt(rev)}")
    if cogs:
        lines.append(f"Cost of Goods Sold: {_fmt(cogs)}")
    if rev and cogs:
        gm = (rev - cogs) / rev * 100
        lines.append(f"Gross Margin: {gm:.2f}%")
    if opex:
        lines.append(f"Operating Expenses: {_fmt(opex)}")
    lines.append(f"Net Income: {_fmt(ni)}")
    if rev:
        nm = ni / rev * 100
        lines.append(f"Net Margin: {nm:.2f}%")
    if cash:
        lines.append(f"Cash: {_fmt(cash)}")
    if ca and cl:
        cr = ca / cl
        lines.append(f"Current Ratio: {cr:.2f}")
    if ar:
        lines.append(f"Accounts Receivable: {_fmt(ar)}")
    if ap:
        lines.append(f"Accounts Payable: {_fmt(ap)}")
    return "\n".join(lines)


def generate_from_kpis(kpis: list[dict]) -> str:
    """Build a summary from a list of KPI dicts (code/name/value)."""
    values = {}
    for k in kpis:
        code = k.get("code")
        val = k.get("value")
        if code is not None and val is not None:
            try:
                values[code] = Decimal(str(val))
            except Exception:
                values[code] = val
    return generate(values)


def format_amount(value, symbol: str = "", style: str = "standard") -> str:
    """``1,234,567.00`` (standard) or ``12.35 L`` / ``1.23 Cr`` (Indian lakh/crore) with an optional currency symbol."""
    from .budget import to_decimal

    n = to_decimal(value)
    sign = "-" if n < 0 else ""
    a = abs(n)
    if style == "indian" and a >= Decimal("10000000"):
        body = f"{a / Decimal('10000000'):,.2f} Cr"
    elif style == "indian" and a >= Decimal("100000"):
        body = f"{a / Decimal('100000'):,.2f} L"
    else:
        body = f"{a:,.2f}"
    return f"{sign}{symbol}{body}"


def narrative(bva: dict, months: list[str] | None = None, client_name: str = "", symbol: str = "",
              style: str = "standard", fx_total: dict | None = None, cash=None) -> str:
    """A short, bulleted, plain-language summary of a budget-vs-actual result (``budget.budget_vs_actual``).

    Deterministic: every figure is taken from ``bva`` (and the optional ``fx_total`` / ``cash``); nothing is estimated or
    invented, a section with no data is left out rather than padded, and the same input always gives the same text. It says
    whether each variance is good or bad news for profit, names the line that hurt most and the one that helped most, and
    flags lines that have no budget.
    """
    from .budget import to_decimal

    fmt = lambda v: format_amount(v, symbol, style)  # noqa: E731
    period = ", ".join(months) if months else "the period"
    who = f"{client_name}'s " if client_name else ""

    def pct(v) -> str:
        return "" if v is None else f" ({to_decimal(v):+.1f}%)"

    def move(section: dict, up: str, down: str) -> str:
        var = to_decimal(section["variance"])
        word = up if var > 0 else down
        return f"{word} budget by {fmt(abs(var))}{pct(section.get('variance_pct'))}"

    inc, exp, net = bva["income"], bva["expenses"], bva["net"]
    net_var = to_decimal(net["variance"])
    verdict = "ahead of" if net_var > 0 else "behind" if net_var < 0 else "level with"
    lines = [f"**In short:** {who}results for {period}: profit of {fmt(net['actual'])} against a budget of {fmt(net['budget'])}, "
             f"{verdict} plan" + (f" by {fmt(abs(net_var))}{pct(net.get('variance_pct'))}" if net_var else "") + "."]
    if to_decimal(inc["budget"]) or to_decimal(inc["actual"]):
        lines.append(f"- Income was {fmt(inc['actual'])}, {move(inc, 'above', 'below') if to_decimal(inc['variance']) else 'on'}"
                     + ("" if to_decimal(inc["variance"]) else " budget") + ".")
    if to_decimal(exp["budget"]) or to_decimal(exp["actual"]):
        lines.append(f"- Expenses were {fmt(exp['actual'])}, {move(exp, 'over', 'under') if to_decimal(exp['variance']) else 'on'}"
                     + ("" if to_decimal(exp["variance"]) else " budget") + ".")
    drivers = bva.get("drivers") or []
    drag = next((d for d in drivers if to_decimal(d["profit_impact"]) < 0), None)
    help_ = next((d for d in drivers if to_decimal(d["profit_impact"]) > 0), None)
    if drag:
        over = "over" if drag["section"] == "expense" else "below"
        lines.append(f"- Biggest drag on profit: {drag['line']}, {over} budget by {fmt(abs(to_decimal(drag['variance'])))}.")
    if help_:
        under = "under" if help_["section"] == "expense" else "above"
        lines.append(f"- Biggest help to profit: {help_['line']}, {under} budget by {fmt(abs(to_decimal(help_['variance'])))}.")
    counts = bva.get("counts") or {}
    if counts.get("unbudgeted"):
        lines.append(f"- {counts['unbudgeted']} line(s) have amounts but no budget, so their variance cannot be judged.")
    if counts.get("adverse") or counts.get("favourable"):
        lines.append(f"- {counts.get('adverse', 0)} line(s) are adverse to budget, {counts.get('favourable', 0)} favourable, "
                     f"{counts.get('on_track', 0)} within tolerance ({bva.get('tolerance_pct')}%).")
    if fx_total and (to_decimal(fx_total.get("fx_variance")) or to_decimal(fx_total.get("volume_variance"))):
        lines.append(f"- Of the foreign-currency revenue variance, {fmt(fx_total['volume_variance'])} is volume and "
                     f"{fmt(fx_total['fx_variance'])} is the exchange rate.")
    if cash is not None:
        lines.append(f"- Cash at period end: {fmt(cash)}.")
    lines += ["", "_Every figure above is taken from the report data; this summary is generated without AI and is repeatable._"]
    return "\n".join(lines)
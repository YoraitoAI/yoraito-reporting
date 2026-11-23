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
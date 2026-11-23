"""KPI definitions and formula evaluation.

Formulas are plain arithmetic expressions referencing named metrics, e.g.
``"revenue - expenses"`` or ``"revenue / total_assets"``. Evaluation is
deterministic and uses ``Decimal``; no LLM is involved.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
from decimal import Decimal, DivisionByZero, InvalidOperation
from typing import Any

KPI_CATEGORIES = ("profitability", "growth", "liquidity", "efficiency", "cash", "custom")

__all__ = ["KPI", "KPI_CATEGORIES", "evaluate_formula", "KPI_REGISTRY", "default_kpis"]


@dataclass(frozen=True)
class KPI:
    code: str
    name: str
    formula: str
    category: str = "custom"
    unit: str = ""
    target: Decimal | None = None
    threshold_green: Decimal | None = None
    threshold_red: Decimal | None = None
    importance: int = 1

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "name": self.name,
            "formula": self.formula,
            "category": self.category,
            "unit": self.unit,
            "target": str(self.target) if self.target is not None else None,
            "threshold_green": str(self.threshold_green) if self.threshold_green is not None else None,
            "threshold_red": str(self.threshold_red) if self.threshold_red is not None else None,
            "importance": self.importance,
        }


def _eval_node(node: ast.AST, ctx: dict[str, Decimal]) -> Decimal:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body, ctx)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool):
            raise ValueError("boolean not allowed in formula")
        if isinstance(node.value, (int, float, str)):
            try:
                return Decimal(str(node.value))
            except (InvalidOperation, ValueError) as exc:
                raise ValueError(f"not a number: {node.value!r}") from exc
        raise ValueError(f"unsupported constant: {node.value!r}")
    if isinstance(node, ast.Name):
        if node.id not in ctx:
            raise KeyError(f"unknown metric {node.id!r}")
        return ctx[node.id]
    if isinstance(node, ast.BinOp):
        left = _eval_node(node.left, ctx)
        right = _eval_node(node.right, ctx)
        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.Div):
            if right == 0:
                raise ZeroDivisionError("division by zero in formula")
            return left / right
        if isinstance(node.op, ast.Pow):
            return left ** right
        if isinstance(node.op, ast.Mod):
            if right == 0:
                raise ZeroDivisionError("modulo by zero in formula")
            return left % right
        raise ValueError(f"unsupported operator: {type(node.op).__name__}")
    if isinstance(node, ast.UnaryOp):
        operand = _eval_node(node.operand, ctx)
        if isinstance(node.op, ast.UAdd):
            return +operand
        if isinstance(node.op, ast.USub):
            return -operand
        raise ValueError(f"unsupported unary operator: {type(node.op).__name__}")
    raise ValueError(f"unsupported expression: {type(node).__name__}")


def evaluate_formula(formula: str, values: dict[str, Any]) -> Decimal:
    """Evaluate ``formula`` against ``values`` (name -> number)."""
    if not isinstance(formula, str) or not formula.strip():
        raise ValueError("formula must be a non-empty string")
    tree = ast.parse(formula, mode="eval")
    ctx = {}
    for key, value in values.items():
        if isinstance(value, Decimal):
            ctx[key] = value
        else:
            ctx[key] = Decimal(str(value))
    return _eval_node(tree, ctx)


KPI_REGISTRY: dict[str, KPI] = {}


def register_kpi(kpi: KPI) -> None:
    KPI_REGISTRY[kpi.code] = kpi


def default_kpis() -> list[KPI]:
    kpis = [
        KPI("revenue", "Revenue", "revenue", "profitability", "currency", importance=5),
        KPI("cogs", "Cost of Goods Sold", "cogs", "profitability", "currency", importance=4),
        KPI("gross_profit", "Gross Profit", "revenue - cogs", "profitability", "currency", importance=5),
        KPI("gross_margin", "Gross Margin %", "(revenue - cogs) / revenue * 100", "profitability", "percent", importance=5),
        KPI("operating_expenses", "Operating Expenses", "operating_expenses", "profitability", "currency", importance=4),
        KPI("net_income", "Net Income", "revenue - cogs - operating_expenses", "profitability", "currency", importance=5),
        KPI("net_margin", "Net Margin %", "(revenue - cogs - operating_expenses) / revenue * 100", "profitability", "percent", importance=5),
        KPI("total_assets", "Total Assets", "total_assets", "liquidity", "currency", importance=4),
        KPI("current_assets", "Current Assets", "current_assets", "liquidity", "currency", importance=4),
        KPI("current_liabilities", "Current Liabilities", "current_liabilities", "liquidity", "currency", importance=4),
        KPI("current_ratio", "Current Ratio", "current_assets / current_liabilities", "liquidity", "ratio", importance=4),
        KPI("cash", "Cash", "cash", "cash", "currency", importance=5),
        KPI("total_liabilities", "Total Liabilities", "total_liabilities", "liquidity", "currency", importance=4),
        KPI("equity", "Equity", "equity", "liquidity", "currency", importance=4),
        KPI("debt_to_equity", "Debt to Equity", "total_liabilities / equity", "liquidity", "ratio", importance=3),
        KPI("ar", "Accounts Receivable", "ar", "efficiency", "currency", importance=4),
        KPI("ap", "Accounts Payable", "ap", "efficiency", "currency", importance=4),
        KPI("dso", "Days Sales Outstanding", "ar / revenue * 365", "efficiency", "days", importance=4),
        KPI("dpo", "Days Payable Outstanding", "ap / cogs * 365", "efficiency", "days", importance=4),
    ]
    for k in kpis:
        register_kpi(k)
    return kpis
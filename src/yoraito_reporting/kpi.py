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

KPI_CATEGORIES = ("profitability", "growth", "liquidity", "efficiency", "cash", "leverage", "operational", "custom")

__all__ = ["KPI", "KPI_CATEGORIES", "evaluate_formula", "KPI_REGISTRY", "default_kpis", "kpi_glossary"]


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
    glossary: str = ""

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
            "glossary": self.glossary,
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


def kpi_glossary() -> dict[str, str]:
    return {k.code: k.glossary for k in KPI_REGISTRY.values() if k.glossary}


def default_kpis() -> list[KPI]:
    kpis = [
        # Profitability
        KPI("revenue", "Revenue", "revenue", "profitability", "currency", importance=5, glossary="Total revenue for the period"),
        KPI("cogs", "Cost of Goods Sold", "cogs", "profitability", "currency", importance=4, glossary="Direct costs of producing goods"),
        KPI("gross_profit", "Gross Profit", "revenue - cogs", "profitability", "currency", importance=5, glossary="Revenue minus COGS"),
        KPI("gross_margin", "Gross Margin %", "(revenue - cogs) / revenue * 100", "profitability", "percent", importance=5, glossary="Gross profit as % of revenue"),
        KPI("operating_expenses", "Operating Expenses", "operating_expenses", "profitability", "currency", importance=4, glossary="SG&A and other operating costs"),
        KPI("net_income", "Net Income", "revenue - cogs - operating_expenses", "profitability", "currency", importance=5, glossary="Bottom line profit"),
        KPI("net_margin", "Net Margin %", "(revenue - cogs - operating_expenses) / revenue * 100", "profitability", "percent", importance=5, glossary="Net income as % of revenue"),
        KPI("ebitda", "EBITDA", "revenue - cogs - operating_expenses + depreciation + amortization", "profitability", "currency", importance=4, glossary="Earnings before interest, tax, depreciation, amortization"),
        KPI("ebit", "EBIT", "revenue - cogs - operating_expenses", "profitability", "currency", importance=4, glossary="Earnings before interest and tax"),
        KPI("operating_margin", "Operating Margin %", "(revenue - cogs - operating_expenses) / revenue * 100", "profitability", "percent", importance=4, glossary="Operating income as % of revenue"),
        KPI("contribution_margin", "Contribution Margin %", "(revenue - cogs) / revenue * 100", "profitability", "percent", importance=3, glossary="Same as gross margin for single-product"),
        # Growth
        KPI("revenue_growth", "Revenue Growth %", "(revenue - prior_revenue) / prior_revenue * 100", "growth", "percent", importance=5, glossary="Revenue growth vs prior period"),
        KPI("profit_growth", "Profit Growth %", "(net_income - prior_net_income) / prior_net_income * 100", "growth", "percent", importance=4, glossary="Net income growth vs prior period"),
        KPI("customer_growth", "Customer Growth %", "(customers - prior_customers) / prior_customers * 100", "growth", "percent", importance=3, glossary="Customer count growth"),
        # Liquidity
        KPI("total_assets", "Total Assets", "total_assets", "liquidity", "currency", importance=4, glossary="Sum of all assets"),
        KPI("current_assets", "Current Assets", "current_assets", "liquidity", "currency", importance=4, glossary="Assets convertible within 12 months"),
        KPI("current_liabilities", "Current Liabilities", "current_liabilities", "liquidity", "currency", importance=4, glossary="Liabilities due within 12 months"),
        KPI("current_ratio", "Current Ratio", "current_assets / current_liabilities", "liquidity", "ratio", importance=4, glossary="Current assets / current liabilities"),
        KPI("quick_ratio", "Quick Ratio", "(current_assets - inventory) / current_liabilities", "liquidity", "ratio", importance=3, glossary="Acid-test ratio"),
        KPI("cash_ratio", "Cash Ratio", "cash / current_liabilities", "liquidity", "ratio", importance=3, glossary="Cash / current liabilities"),
        KPI("working_capital", "Working Capital", "current_assets - current_liabilities", "liquidity", "currency", importance=4, glossary="Current assets minus current liabilities"),
        KPI("total_liabilities", "Total Liabilities", "total_liabilities", "liquidity", "currency", importance=4, glossary="Sum of all liabilities"),
        KPI("equity", "Equity", "equity", "liquidity", "currency", importance=4, glossary="Total shareholders' equity"),
        KPI("debt_to_equity", "Debt to Equity", "total_liabilities / equity", "liquidity", "ratio", importance=3, glossary="Total liabilities / equity"),
        KPI("debt_ratio", "Debt Ratio", "total_liabilities / total_assets", "liquidity", "ratio", importance=3, glossary="Total liabilities / total assets"),
        # Cash
        KPI("cash", "Cash", "cash", "cash", "currency", importance=5, glossary="Cash and cash equivalents"),
        KPI("operating_cash_flow", "Operating Cash Flow", "operating_cash_flow", "cash", "currency", importance=4, glossary="Cash from operations"),
        KPI("free_cash_flow", "Free Cash Flow", "operating_cash_flow - capex", "cash", "currency", importance=4, glossary="Operating cash flow minus capex"),
        KPI("cash_conversion", "Cash Conversion Cycle", "dso + dio - dpo", "cash", "days", importance=3, glossary="DSO + DIO - DPO"),
        # Efficiency
        KPI("ar", "Accounts Receivable", "ar", "efficiency", "currency", importance=4, glossary="Outstanding customer invoices"),
        KPI("ap", "Accounts Payable", "ap", "efficiency", "currency", importance=4, glossary="Outstanding supplier invoices"),
        KPI("dso", "Days Sales Outstanding", "ar / revenue * days", "efficiency", "days", importance=4, glossary="Average days to collect receivables"),
        KPI("dpo", "Days Payable Outstanding", "ap / cogs * days", "efficiency", "days", importance=4, glossary="Average days to pay suppliers"),
        KPI("dio", "Days Inventory Outstanding", "inventory / cogs * days", "efficiency", "days", importance=3, glossary="Average days inventory held"),
        KPI("asset_turnover", "Asset Turnover", "revenue / total_assets", "efficiency", "ratio", importance=3, glossary="Revenue / total assets"),
        KPI("inventory_turnover", "Inventory Turnover", "cogs / inventory", "efficiency", "ratio", importance=3, glossary="COGS / inventory"),
        KPI("receivables_turnover", "Receivables Turnover", "revenue / ar", "efficiency", "ratio", importance=3, glossary="Revenue / accounts receivable"),
        # Leverage
        KPI("interest_coverage", "Interest Coverage", "ebit / interest_expense", "leverage", "ratio", importance=3, glossary="EBIT / interest expense"),
        KPI("debt_service_coverage", "Debt Service Coverage", "net_income / (interest_expense + principal_payments)", "leverage", "ratio", importance=3, glossary="Net income / debt service"),
        # Operational
        KPI("employees", "Employees", "employees", "operational", "count", importance=3, glossary="Number of employees"),
        KPI("revenue_per_employee", "Revenue per Employee", "revenue / employees", "operational", "currency", importance=3, glossary="Revenue / employee count"),
        KPI("customers", "Customers", "customers", "operational", "count", importance=3, glossary="Number of customers"),
        KPI("revenue_per_customer", "Revenue per Customer", "revenue / customers", "operational", "currency", importance=3, glossary="Revenue / customer count"),
        # Inventory
        KPI("inventory", "Inventory", "inventory", "efficiency", "currency", importance=3, glossary="Inventory value"),
        # Depreciation/Amortization
        KPI("depreciation", "Depreciation", "depreciation", "profitability", "currency", importance=2, glossary="Depreciation expense"),
        KPI("amortization", "Amortization", "amortization", "profitability", "currency", importance=2, glossary="Amortization expense"),
        # Capex
        KPI("capex", "Capital Expenditure", "capex", "cash", "currency", importance=3, glossary="Capital expenditure"),
        # Interest
        KPI("interest_expense", "Interest Expense", "interest_expense", "profitability", "currency", importance=2, glossary="Interest expense"),
        # Prior period references
        KPI("prior_revenue", "Prior Period Revenue", "prior_revenue", "growth", "currency", importance=2, glossary="Revenue in prior period"),
        KPI("prior_net_income", "Prior Period Net Income", "prior_net_income", "growth", "currency", importance=2, glossary="Net income in prior period"),
        KPI("prior_customers", "Prior Period Customers", "prior_customers", "growth", "count", importance=2, glossary="Customer count in prior period"),
    ]
    for k in kpis:
        register_kpi(k)
    return kpis
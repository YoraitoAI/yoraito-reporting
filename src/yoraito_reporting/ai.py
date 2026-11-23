"""AI integration helpers.

AI proposes; code executes. The LLM never computes numbers: it may draft
text or propose SQL, and the code validates and runs it. No AI-generated
numbers ever reach the output.
"""

from __future__ import annotations

import os
import re
from decimal import Decimal
from typing import Any, Callable

from yoraito_core.llm import LLM
from .query import run_sql
from .money import percentage_change


def llm_from_env(prefix: str = "YORAITO") -> LLM | None:
    """Build a core LLM from environment variables, or None if no model configured."""
    try:
        llm = LLM.from_env(prefix=prefix)
    except Exception:
        return None
    if not llm.config.model:
        return None
    return llm


def as_callable(llm: LLM) -> Callable[[str], str]:
    """Wrap a core LLM into the simple (prompt -> str) callable used by ai helpers."""
    def call(prompt: str) -> str:
        return llm.get_llm_call()(prompt)
    return call


def _llm(llm: Callable[[str], str], prompt: str) -> str:
    return llm(prompt)


def draft_commentary(llm: Callable[[str], str], data: dict[str, Any]) -> str:
    prompt = f"Draft a short factual commentary for this financial data (no invented numbers): {data}"
    return _llm(llm, prompt)


def suggest_anomaly(llm: Callable[[str], str], series: list[Any]) -> str:
    prompt = f"Identify anomalies in this series (numbers already computed): {series}"
    return _llm(llm, prompt)


def nl_to_sql(llm: Callable[[str], str], question: str, schema_hint: str) -> str:
    """Ask the LLM to propose a SELECT SQL query. Code validates it."""
    prompt = (f"Given this schema:\n{schema_hint}\n\n"
              f"Write a single SELECT SQL query (no semicolons, no multiple statements) "
              f"to answer: {question}\nReturn only the SQL.")
    sql = _llm(llm, prompt).strip()
    # strip code fences
    sql = re.sub(r"^```(?:sql)?\s*", "", sql, flags=re.I)
    sql = re.sub(r"\s*```$", "", sql)
    return sql.strip()


def _is_safe_sql(sql: str) -> bool:
    s = sql.strip().rstrip(";").strip()
    if ";" in s:
        return False
    low = s.lower()
    if not low.startswith("select"):
        return False
    forbidden = ("insert", "update", "delete", "drop", "alter", "create", "attach", "copy")
    for w in forbidden:
        if re.search(r"\b" + w + r"\b", low):
            return False
    return True


def run_nl_query(llm: Callable[[str], str], question: str, schema_hint: str,
                 store, tenant_id: str) -> dict[str, Any]:
    """Propose SQL via LLM, validate, execute via code. Returns results."""
    sql = nl_to_sql(llm, question, schema_hint)
    if not _is_safe_sql(sql):
        raise ValueError(f"unsafe or non-SELECT SQL proposed: {sql}")
    sql = sql.strip().rstrip(";").strip()
    rows = run_sql(store, tenant_id, sql)
    return {"question": question, "sql": sql, "rows": rows}


def detect_anomalies(series: list[float], z_threshold: float = 1.5) -> list[dict[str, Any]]:
    """Code-based outlier detection (z-score). No LLM, no invented numbers."""
    if not series:
        return []
    n = len(series)
    mean = sum(series) / n
    var = sum((x - mean) ** 2 for x in series) / n
    std = var ** 0.5
    out = []
    for i, x in enumerate(series):
        z = (x - mean) / std if std else 0.0
        if abs(z) >= z_threshold:
            out.append({"index": i, "value": x, "z_score": round(z, 3)})
    return out
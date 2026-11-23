"""AI integration helpers. LLM proposes text; code computes numbers."""

from __future__ import annotations

from typing import Callable, Any


def draft_commentary(llm: Callable[[str], str], data: dict[str, Any]) -> str:
    prompt = f"Draft a short commentary for this financial data: {data}"
    return llm(prompt)


def suggest_anomaly(llm: Callable[[str], str], series: list[object]) -> str:
    prompt = f"Identify anomalies in this series: {series}"
    return llm(prompt)
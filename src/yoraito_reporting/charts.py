"""Chart helpers (config dicts for ECharts)."""

from __future__ import annotations


def bar_chart(title: str, data: list[tuple[str, float]]) -> dict:
    return {"title": {"text": title}, "xAxis": {"type": "category", "data": [d[0] for d in data]},
            "yAxis": {"type": "value"}, "series": [{"type": "bar", "data": [d[1] for d in data]}]}


def line_chart(title: str, data: list[tuple[str, float]]) -> dict:
    return {"title": {"text": title}, "xAxis": {"type": "category", "data": [d[0] for d in data]},
            "yAxis": {"type": "value"}, "series": [{"type": "line", "data": [d[1] for d in data]}]}
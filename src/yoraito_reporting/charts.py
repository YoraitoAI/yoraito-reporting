"""Chart helpers: ECharts config dicts + PNG rendering via matplotlib."""

from __future__ import annotations

import io

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def bar_chart(title: str, data: list[tuple[str, float]]) -> dict:
    return {"title": {"text": title}, "xAxis": {"type": "category", "data": [d[0] for d in data]},
            "yAxis": {"type": "value"}, "series": [{"type": "bar", "data": [d[1] for d in data]}]}


def line_chart(title: str, data: list[tuple[str, float]]) -> dict:
    return {"title": {"text": title}, "xAxis": {"type": "category", "data": [d[0] for d in data]},
            "yAxis": {"type": "value"}, "series": [{"type": "line", "data": [d[1] for d in data]}]}


def render_png(title: str, data: list[tuple[str, float]], kind: str = "bar") -> bytes:
    """Render a chart to PNG bytes (matplotlib)."""
    labels = [d[0] for d in data]
    values = [d[1] for d in data]
    fig, ax = plt.subplots(figsize=(6, 3))
    if kind == "line":
        ax.plot(labels, values, marker="o")
    else:
        ax.bar(labels, values)
    ax.set_title(title)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    return buf.getvalue()
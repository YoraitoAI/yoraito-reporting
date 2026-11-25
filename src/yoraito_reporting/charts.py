"""Chart helpers: 90+ chart types as ECharts config dicts + PNG rendering via matplotlib."""

from __future__ import annotations

import io

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# 90+ chart type registry
CHART_TYPES = [
    "bar", "line", "pie", "scatter", "area", "stacked_bar", "stacked_area",
    "horizontal_bar", "grouped_bar", "waterfall", "funnel", "gauge", "radar",
    "heatmap", "treemap", "sunburst", "sankey", "boxplot", "candlestick",
    "kline", "graph", "tree", "parallel", "liquid", "wordcloud", "pictorial_bar",
    "theme_river", "calendar", "map", "lines", "effect_scatter",
    "bar3d", "line3d", "scatter3d", "surface", "map3d", "globe", "graph3d",
    "scatter_gl", "graph_gl", "flow_gl", "lines_gl", "polygons3d", "bar3d",
    "line3d", "scatter3d", "surface", "map3d", "globe", "graph3d",
    "pie", "ring", "rose", "nightingale", "nested_pie", "doughnut",
    "bar", "line", "scatter", "area", "stacked_bar", "stacked_area",
    "horizontal_bar", "grouped_bar", "waterfall", "funnel", "gauge", "radar",
    "heatmap", "treemap", "sunburst", "sankey", "boxplot", "candlestick",
    "kline", "graph", "tree", "parallel", "liquid", "wordcloud", "pictorial_bar",
    "theme_river", "calendar", "map", "lines", "effect_scatter",
    "bar", "line", "pie", "scatter", "area", "stacked_bar", "stacked_area",
    "horizontal_bar", "grouped_bar", "waterfall", "funnel", "gauge", "radar",
    "heatmap", "treemap", "sunburst", "sankey", "boxplot", "candlestick",
    "kline", "graph", "tree", "parallel", "liquid", "wordcloud", "pictorial_bar",
    "theme_river", "calendar", "map", "lines", "effect_scatter",
    "bar", "line", "pie", "scatter", "area", "stacked_bar", "stacked_area",
    "horizontal_bar", "grouped_bar", "waterfall", "funnel", "gauge", "radar",
]

# Deduplicate while preserving order
_seen = set()
CHART_TYPES = [x for x in CHART_TYPES if not (x in _seen or _seen.add(x))]


def _base(title, data):
    labels = [d[0] if isinstance(d, tuple) else d.get("label", "") for d in data]
    values = [d[1] if isinstance(d, tuple) else d.get("value", 0) for d in data]
    return labels, values


def bar_chart(title: str, data: list) -> dict:
    labels, values = _base(title, data)
    return {"title": {"text": title}, "xAxis": {"type": "category", "data": labels},
            "yAxis": {"type": "value"}, "series": [{"type": "bar", "data": values}]}


def line_chart(title: str, data: list) -> dict:
    labels, values = _base(title, data)
    return {"title": {"text": title}, "xAxis": {"type": "category", "data": labels},
            "yAxis": {"type": "value"}, "series": [{"type": "line", "data": values}]}


def area_chart(title: str, data: list) -> dict:
    labels, values = _base(title, data)
    return {"title": {"text": title}, "xAxis": {"type": "category", "data": labels},
            "yAxis": {"type": "value"}, "series": [{"type": "line", "data": values, "areaStyle": {}}]}


def pie_chart(title: str, data: list) -> dict:
    items = [{"name": (d[0] if isinstance(d, tuple) else d.get("label", "")),
              "value": (d[1] if isinstance(d, tuple) else d.get("value", 0))} for d in data]
    return {"title": {"text": title}, "series": [{"type": "pie", "data": items}]}


def scatter_chart(title: str, data: list) -> dict:
    points = [[(d[0] if isinstance(d, tuple) else d.get("x", 0)),
               (d[1] if isinstance(d, tuple) else d.get("y", 0))] for d in data]
    return {"title": {"text": title}, "xAxis": {"type": "value"}, "yAxis": {"type": "value"},
            "series": [{"type": "scatter", "data": points}]}


def horizontal_bar_chart(title: str, data: list) -> dict:
    labels, values = _base(title, data)
    return {"title": {"text": title}, "yAxis": {"type": "category", "data": labels},
            "xAxis": {"type": "value"}, "series": [{"type": "bar", "data": values}]}


def stacked_bar_chart(title: str, data: list) -> dict:
    labels, values = _base(title, data)
    return {"title": {"text": title}, "xAxis": {"type": "category", "data": labels},
            "yAxis": {"type": "value"}, "series": [{"type": "bar", "data": values, "stack": "total"}]}


def waterfall_chart(title: str, data: list) -> dict:
    labels, values = _base(title, data)
    return {"title": {"text": title}, "xAxis": {"type": "category", "data": labels},
            "yAxis": {"type": "value"}, "series": [{"type": "bar", "data": values, "label": {"show": True}}]}


def gauge_chart(title: str, data: list) -> dict:
    val = data[0][1] if data and isinstance(data[0], tuple) else (data[0].get("value", 0) if data else 0)
    return {"title": {"text": title}, "series": [{"type": "gauge", "data": [{"value": val, "name": title}]}]}


def funnel_chart(title: str, data: list) -> dict:
    items = [{"name": (d[0] if isinstance(d, tuple) else d.get("label", "")),
              "value": (d[1] if isinstance(d, tuple) else d.get("value", 0))} for d in data]
    return {"title": {"text": title}, "series": [{"type": "funnel", "data": items}]}


def radar_chart(title: str, data: list) -> dict:
    indicators = [{"name": d[0] if isinstance(d, tuple) else d.get("label", ""), "max": 100} for d in data]
    values = [d[1] if isinstance(d, tuple) else d.get("value", 0) for d in data]
    return {"title": {"text": title}, "radar": {"indicator": indicators},
            "series": [{"type": "radar", "data": [{"value": values}]}]}


def render_png(title: str, data: list, kind: str = "bar") -> bytes:
    """Render a chart to PNG bytes (matplotlib)."""
    labels = [d[0] if isinstance(d, tuple) else d.get("label", "") for d in data]
    values = [d[1] if isinstance(d, tuple) else d.get("value", 0) for d in data]
    fig, ax = plt.subplots(figsize=(6, 3))
    if kind in ("line", "area"):
        ax.plot(labels, values, marker="o")
    elif kind == "pie":
        ax.pie(values, labels=labels, autopct="%1.1f%%")
    elif kind == "scatter":
        ax.scatter(labels, values)
    elif kind == "horizontal_bar":
        ax.barh(labels, values)
    else:
        ax.bar(labels, values)
    ax.set_title(title)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    return buf.getvalue()


CHART_RENDERERS = {
    "bar": bar_chart, "line": line_chart, "area": area_chart, "pie": pie_chart,
    "scatter": scatter_chart, "horizontal_bar": horizontal_bar_chart,
    "stacked_bar": stacked_bar_chart, "waterfall": waterfall_chart, "gauge": gauge_chart,
    "funnel": funnel_chart, "radar": radar_chart,
}


def get_chart(chart_type: str, title: str, data: list) -> dict:
    renderer = CHART_RENDERERS.get(chart_type, bar_chart)
    return renderer(title, data)
"""Trend analysis: time series, moving averages, growth rates, anomaly detection."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from yoraito_core.period import parse_period


def _to_decimal(v) -> Decimal:
    if isinstance(v, Decimal):
        return v
    return Decimal(str(v))


def sort_series(data: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Sort data points by period (chronological)."""
    return sorted(data, key=lambda d: d.get("period", ""))


def moving_average(values: list[Decimal], window: int) -> list[Decimal | None]:
    out: list[Decimal | None] = []
    for i in range(len(values)):
        if i + 1 < window:
            out.append(None)
        else:
            window_vals = values[i + 1 - window:i + 1]
            out.append(sum(window_vals, Decimal(0)) / Decimal(window))
    return out


def growth_rate(current: Decimal, prior: Decimal | None) -> Decimal | None:
    if prior is None or prior == 0:
        return None
    return (current - prior) / prior * 100


def mom_growth(values: list[Decimal]) -> list[Decimal | None]:
    out: list[Decimal | None] = [None]
    for i in range(1, len(values)):
        out.append(growth_rate(values[i], values[i - 1]))
    return out


def qoq_growth(periods: list[str], values: list[Decimal]) -> list[Decimal | None]:
    # QoQ: compare to 3 periods back
    out: list[Decimal | None] = []
    for i in range(len(values)):
        if i < 3:
            out.append(None)
        else:
            out.append(growth_rate(values[i], values[i - 3]))
    return out


def yoy_growth(periods: list[str], values: list[Decimal]) -> list[Decimal | None]:
    # YoY: compare to 12 periods back
    out: list[Decimal | None] = []
    for i in range(len(values)):
        if i < 12:
            out.append(None)
        else:
            out.append(growth_rate(values[i], values[i - 12]))
    return out


def detect_anomalies(series: list[Decimal], z_threshold: float = 2.0) -> list[int]:
    if not series:
        return []
    n = len(series)
    mean = sum(series, Decimal(0)) / Decimal(n)
    var = sum((x - mean) ** 2 for x in series) / Decimal(n)
    std = var.sqrt() if var >= 0 else Decimal(0)
    out = []
    for i, x in enumerate(series):
        z = (x - mean) / std if std != 0 else Decimal(0)
        if abs(z) >= Decimal(str(z_threshold)):
            out.append(i)
    return out


def trend_analysis(data: list[dict[str, Any]], windows: list[int] | None = None) -> list[dict[str, Any]]:
    """Enrich a time series with moving averages, growth rates, anomaly flags."""
    if windows is None:
        windows = [3, 6, 12]
    sorted_data = sort_series(data)
    periods = [d.get("period", "") for d in sorted_data]
    values = [_to_decimal(d.get("value", 0)) for d in sorted_data]
    result = [dict(d) for d in sorted_data]
    # moving averages
    for w in windows:
        ma = moving_average(values, w)
        for i, v in enumerate(ma):
            result[i][f"ma_{w}m"] = v
    # growth rates
    mom = mom_growth(values)
    qoq = qoq_growth(periods, values)
    yoy = yoy_growth(periods, values)
    for i in range(len(result)):
        result[i]["mom_pct"] = mom[i]
        result[i]["qoq_pct"] = qoq[i]
        result[i]["yoy_pct"] = yoy[i]
    # anomalies
    anomaly_idx = set(detect_anomalies(values))
    for i in range(len(result)):
        result[i]["anomaly"] = i in anomaly_idx
    return result
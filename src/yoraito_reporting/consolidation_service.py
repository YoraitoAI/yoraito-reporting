"""Thin wrapper around yoraito_core.consolidation for reporting."""

from __future__ import annotations

from typing import Any

from yoraito_core.consolidation import consolidate, group, chart, fx, mapping


def consolidated_trial_balance(store, tenant_id: str, group_id: str, as_of) -> Any:
    return consolidate.consolidated_trial_balance(store, group_id, as_of)


def consolidated_profit_and_loss(store, tenant_id: str, group_id: str, start, end) -> Any:
    return consolidate.consolidated_profit_and_loss(store, group_id, start, end)


def standard_chart():
    return chart.DEFAULT_CHART


def validate_chart(chart_obj):
    return chart.validate_chart(chart_obj)


def list_groups(store):
    return group.list_groups(store) if hasattr(group, "list_groups") else []
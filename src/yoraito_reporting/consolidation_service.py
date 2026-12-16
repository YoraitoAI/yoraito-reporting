"""Consolidation service: multi-entity, multi-currency, eliminations.

Wraps yoraito_core.consolidation. Provides reporting-specific orchestration.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from yoraito_core.consolidation import consolidate, group, chart, fx, mapping, suggest
from yoraito_core.storage import SnapshotStore


def create_group(store: SnapshotStore, group_id: str, name: str, reporting_currency: str = "USD",
                 fiscal_year_start_month: int = 1) -> Any:
    return group.create_group(store, group_id, name, reporting_currency, fiscal_year_start_month)


def add_member(store: SnapshotStore, group_id: str, member_tenant_id: str) -> Any:
    return group.add_member(store, group_id, member_tenant_id)


def list_groups(store: SnapshotStore) -> list:
    return group.list_groups(store) if hasattr(group, "list_groups") else []


def consolidated_trial_balance(store: SnapshotStore, group_id: str, as_of: date, basis: str = "Accrual") -> Any:
    return consolidate.consolidated_trial_balance(store, group_id, as_of, basis)


def consolidated_profit_and_loss(store: SnapshotStore, group_id: str, start: date, end: date,
                                 basis: str = "Accrual") -> Any:
    return consolidate.consolidated_profit_and_loss(store, group_id, start, end, basis)


def standard_chart():
    return chart.DEFAULT_CHART


def validate_chart(c) -> Any:
    return chart.validate_chart(c)


def suggest_mappings(store: SnapshotStore, group_id: str, member_tenant_id: str) -> Any:
    return suggest.suggest_mappings(store, group_id, member_tenant_id)


def fx_convert(amount: Decimal, rate: Decimal, to_currency: str) -> Decimal:
    return fx.convert(amount, rate, to_currency)


def list_fx_rates(store: SnapshotStore, group_id: str) -> Any:
    return fx.list_rates(store, group_id) if hasattr(fx, "list_rates") else []
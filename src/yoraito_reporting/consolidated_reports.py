"""Consolidated reports: build custom management reports for consolidated groups."""

from __future__ import annotations

from typing import Any

from .consolidation_service import consolidated_trial_balance, consolidated_profit_and_loss


def build_consolidated_report(group_id: str, store, as_of, sections: list[str] | None = None) -> dict[str, Any]:
    sections = sections or ["trial_balance", "profit_and_loss"]
    result = {"group_id": group_id, "as_of": str(as_of), "sections": {}}
    for s in sections:
        if s == "trial_balance":
            try:
                result["sections"]["trial_balance"] = str(consolidated_trial_balance(store, group_id, as_of))
            except Exception as e:
                result["sections"]["trial_balance"] = {"error": str(e)}
        elif s == "profit_and_loss":
            try:
                from datetime import date, timedelta
                start = as_of.replace(day=1)
                result["sections"]["profit_and_loss"] = str(consolidated_profit_and_loss(store, group_id, start, as_of))
            except Exception as e:
                result["sections"]["profit_and_loss"] = {"error": str(e)}
    return result
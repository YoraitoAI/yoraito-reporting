"""Report service: create -> generate -> publish -> archive lifecycle."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from .events import EventLog
from .replay import replay as replay_events
from .states import check_transition, DRAFT

__all__ = ["Actor", "ReportService", "NotFound"]


class NotFound(Exception):
    pass


@dataclass(frozen=True)
class Actor:
    user_id: str
    roles: frozenset[str] = field(default_factory=frozenset)


class ReportService:
    def __init__(self, log: EventLog, base_currency: str = "USD") -> None:
        self.log = log
        self.base_currency = base_currency
        self._reports: dict[str, dict[str, Any]] = {}

    def _replay(self) -> None:
        self._reports = {k: dict(v) for k, v in replay_events(self.log.read()).items()}

    def create(self, actor: Actor, title: str, kind: str = "report", entity_id: str | None = None,
               period: str = "") -> dict[str, Any]:
        import uuid
        rid = str(uuid.uuid4())
        self.log.append("report_created", rid, actor.user_id, {
            "title": title, "kind": kind, "entity_id": entity_id, "period": period,
        })
        self._replay()
        return self.get(rid)

    def get(self, report_id: str) -> dict[str, Any]:
        self._replay()
        if report_id not in self._reports:
            raise NotFound(f"report {report_id} not found")
        return dict(self._reports[report_id])

    def all(self) -> dict[str, dict[str, Any]]:
        self._replay()
        return {k: dict(v) for k, v in self._reports.items()}

    def generate(self, actor: Actor, report_id: str) -> dict[str, Any]:
        self._replay()
        r = self._reports[report_id]
        check_transition(r["status"], "generate")
        self.log.append("report_generating", report_id, actor.user_id, {})
        self.log.append("report_generated", report_id, actor.user_id, {})
        self._replay()
        return self.get(report_id)

    def publish(self, actor: Actor, report_id: str) -> dict[str, Any]:
        self._replay()
        r = self._reports[report_id]
        check_transition(r["status"], "publish")
        self.log.append("report_published", report_id, actor.user_id, {})
        self._replay()
        return self.get(report_id)

    def archive(self, actor: Actor, report_id: str) -> dict[str, Any]:
        self._replay()
        r = self._reports[report_id]
        check_transition(r["status"], "archive")
        self.log.append("report_archived", report_id, actor.user_id, {})
        self._replay()
        return self.get(report_id)
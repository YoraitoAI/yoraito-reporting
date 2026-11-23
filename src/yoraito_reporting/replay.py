"""Replay the event log to reconstruct report state.

The event log is the source of truth; report state is always a projection
of its events. :func:`replay` is pure (no I/O, no global state), so it can
be used by the service, by snapshots, and by tests.
"""

from __future__ import annotations

from .states import DRAFT, check_transition


def _empty_report(report_id: str, actor: str, ts: str) -> dict:
    return {
        "report_id": report_id,
        "status": DRAFT,
        "title": "",
        "kind": "report",
        "entity_id": None,
        "period": "",
        "created_by": actor,
        "created_at": ts,
        "events": 0,
    }


def replay(events: list[dict]) -> dict[str, dict]:
    """Reconstruct ``{report_id: state}`` from an ordered list of events."""
    reports: dict[str, dict] = {}
    for event in events:
        rid = event["report_id"]
        r = reports.setdefault(rid, _empty_report(rid, event["actor"], event["ts"]))
        r["events"] = r.get("events", 0) + 1
        et = event["type"]
        payload = event.get("payload") or {}
        if et == "report_created":
            r["title"] = payload.get("title", r["title"])
            r["kind"] = payload.get("kind", r["kind"])
            r["entity_id"] = payload.get("entity_id", r["entity_id"])
            r["period"] = payload.get("period", r["period"])
            r["status"] = DRAFT
        elif et == "report_generating":
            r["status"] = "generating"
        elif et == "report_generated":
            r["status"] = "ready"
        elif et == "report_published":
            r["status"] = "published"
        elif et == "report_archived":
            r["status"] = "archived"
        elif et == "report_updated":
            for k, v in payload.items():
                r[k] = v
    return reports


def replay_one(events: list[dict], report_id: str) -> dict | None:
    reports = replay(events)
    r = reports.get(report_id)
    return dict(r) if r is not None else None
"""Review, comments and sign-off for a report, recorded in a tamper-evident log.

A report is only finished when a person has looked at it and said so. Each report moves
``pending -> submitted -> approved`` (or ``rejected`` and back), always with the name of whoever acted, and every step,
comment and decision is appended to a hash-chained :class:`~yoraito_reporting.events.EventLog` (``verify()`` proves
nothing was edited or removed). Ported in spirit from reedai's review workflow.

Rules, enforced here and not in the UI:

* **Critical gate**: a report cannot be approved while a critical reliability check fails (``checks.run_battery``).
* **Acknowledged warnings**: approving with warnings or non-critical failures needs a comment saying why.
* **Reasons for negative decisions**: rejecting or reopening needs a comment.
* **Four eyes** (on by default; the single-user app turns it off): a report is approved only after it was submitted, and never by
  the person who submitted it.
* **Approval does not outlive the numbers**: a decision records a hash of the data it was about; if the data later
  differs, the report shows as ``pending`` again with the reason, so a stale approval can never be read as current.

Review events live in their own log (not the report lifecycle log) so they cannot interfere with report state.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from .events import EventLog

STATUSES = ("pending", "submitted", "approved", "rejected")
MAX_NAME, MAX_TEXT = 80, 1000


class ReviewError(ValueError):
    """A review action that is not allowed (wrong state, closed gate, missing name or comment)."""


def data_hash(data: Any) -> str:
    """Stable fingerprint of the report data a decision is about."""
    return hashlib.sha256(json.dumps(data, sort_keys=True, default=str).encode("utf-8")).hexdigest()


def _clean(value: str | None, limit: int) -> str:
    return (value or "").strip()[:limit]


class ReviewStore:
    def __init__(self, log: EventLog, four_eyes_required: bool = True) -> None:
        self.log = log
        self.four_eyes_required = four_eyes_required      # False for the single-user app, where one person prepares and approves

    # -- reading ---------------------------------------------------------------------------------------------

    def status(self, report_id: str, current_hash: str | None = None) -> dict:
        state, prepared_by, approved_by, decided_hash, last_comment = "pending", None, None, None, ""
        comments, audit = [], []
        for ev in self.log.read(report_id):
            p, kind = ev.get("payload") or {}, ev["type"]
            entry = {"at": ev["ts"], "actor": ev["actor"], "action": kind.replace("review_", ""), "seq": ev["seq"], **p}
            audit.append(entry)
            if kind == "review_comment":
                comments.append({"at": ev["ts"], "author": ev["actor"], "text": p.get("text", ""), "line": p.get("line")})
            elif kind == "review_submitted":
                state, prepared_by, approved_by, decided_hash, last_comment = "submitted", ev["actor"], None, p.get("data_hash"), p.get("comment", "")
            elif kind == "review_approved":
                state, approved_by, decided_hash, last_comment = "approved", ev["actor"], p.get("data_hash"), p.get("comment", "")
            elif kind == "review_rejected":
                state, approved_by, decided_hash, last_comment = "rejected", ev["actor"], None, p.get("comment", "")
            elif kind == "review_reopened":
                state, prepared_by, approved_by, decided_hash, last_comment = "pending", None, None, None, p.get("comment", "")
        stale = bool(state in ("submitted", "approved") and current_hash and decided_hash and decided_hash != current_hash)
        effective = "pending" if stale else state
        four_eyes = None
        if effective == "approved" and prepared_by and approved_by:
            four_eyes = prepared_by.strip().lower() != approved_by.strip().lower()
        return {
            "report_id": report_id, "status": effective, "recorded_status": state, "stale": stale,
            "reset_reason": f"The report data changed after it was {state}." if stale else None,
            "prepared_by": None if stale else prepared_by, "approved_by": None if stale else approved_by,
            "four_eyes": four_eyes, "comment": last_comment, "comments": comments, "audit": list(reversed(audit)),
            "can": {"submit": effective in ("pending", "rejected"), "approve": effective in ("pending", "submitted"),
                    "reject": effective in ("submitted", "approved"), "reopen": effective in ("submitted", "approved", "rejected")},
        }

    # -- acting ----------------------------------------------------------------------------------------------

    def _actor(self, actor: str) -> str:
        actor = _clean(actor, MAX_NAME)
        if not actor:
            raise ReviewError("Enter your name first: review decisions are recorded against a person.")
        return actor

    def comment(self, report_id: str, actor: str, text: str, line: str | None = None) -> dict:
        actor, text = self._actor(actor), _clean(text, MAX_TEXT)
        if not text:
            raise ReviewError("A comment cannot be empty.")
        return self.log.append("review_comment", report_id, actor, {"text": text, "line": _clean(line, 200) or None})

    def act(self, report_id: str, action: str, actor: str, comment: str = "", fingerprint: str | None = None,
            checks: dict | None = None) -> dict:
        """Submit, approve, reject or reopen.

        ``fingerprint`` is :func:`data_hash` of the data the decision is about (so a later change shows as stale);
        ``checks`` is the reliability battery for that data (needed to approve).
        """
        if action not in ("submit", "approve", "reject", "reopen"):
            raise ReviewError(f"Unknown action {action!r}. Use submit, approve, reject or reopen.")
        actor, comment = self._actor(actor), _clean(comment, MAX_TEXT)
        h = fingerprint
        st0 = self.status(report_id, h)
        current = st0["status"]
        if action == "submit":
            if current not in ("pending", "rejected"):
                raise ReviewError(f"Cannot submit: this report is already {current}.")
            self.log.append("review_submitted", report_id, actor, {"comment": comment, "data_hash": h})
        elif action == "approve":
            if current != "submitted":
                raise ReviewError(f"Cannot approve: the report must be submitted for review first (it is {current}).")
            if self.four_eyes_required and (st0.get("prepared_by") or "").strip().lower() == actor.strip().lower():
                raise ReviewError("The person who prepared this report cannot also approve it: ask a second person to review it.")
            if checks is None or not checks.get("has_data"):
                raise ReviewError("Cannot approve without checks: send the report data so the reliability checks can run.")
            if not checks.get("gate_open"):
                raise ReviewError("Cannot approve while a critical check fails: " + " | ".join(checks.get("blockers") or []))
            outstanding = int(checks.get("warn", 0)) + int(checks.get("fail", 0))
            if outstanding and not comment:
                raise ReviewError(f"{outstanding} check(s) still show a warning. Add a comment saying why you are approving anyway.")
            self.log.append("review_approved", report_id, actor, {
                "comment": comment, "data_hash": h, "checks": {k: checks.get(k) for k in ("pass", "warn", "fail", "critical")}})
        elif action == "reject":
            if current not in ("submitted", "approved"):
                raise ReviewError(f"Cannot reject: this report is {current}. Only a submitted or approved report can be rejected.")
            if not comment:
                raise ReviewError("Say what is wrong: a rejection needs a comment.")
            self.log.append("review_rejected", report_id, actor, {"comment": comment})
        else:
            if current not in ("submitted", "approved", "rejected"):
                raise ReviewError(f"Nothing to reopen: this report is {current}.")
            if not comment:
                raise ReviewError("Say why it is being reopened: add a comment.")
            self.log.append("review_reopened", report_id, actor, {"comment": comment})
        return self.status(report_id, h)

"""Report lifecycle state machine.

States: draft -> generating -> ready -> published (-> archived).
"""

from __future__ import annotations

DRAFT = "draft"
GENERATING = "generating"
READY = "ready"
PUBLISHED = "published"
ARCHIVED = "archived"

STATUSES = (DRAFT, GENERATING, READY, PUBLISHED, ARCHIVED)

TRANSITIONS: dict[str, tuple[frozenset[str], str]] = {
    "generate": (frozenset({DRAFT, READY}), GENERATING),
    "complete": (frozenset({GENERATING}), READY),
    "fail": (frozenset({GENERATING}), DRAFT),
    "publish": (frozenset({READY}), PUBLISHED),
    "unpublish": (frozenset({PUBLISHED}), READY),
    "archive": (frozenset({READY, PUBLISHED}), ARCHIVED),
    "restore": (frozenset({ARCHIVED}), DRAFT),
}

TERMINAL = frozenset({ARCHIVED})


class TransitionError(ValueError):
    pass


def check_transition(status: str, action: str) -> str:
    if action not in TRANSITIONS:
        raise TransitionError(f"unknown action {action!r}")
    allowed, result = TRANSITIONS[action]
    if status not in allowed:
        raise TransitionError(f"cannot {action} a report that is {status}")
    return result
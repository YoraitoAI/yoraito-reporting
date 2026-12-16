"""Auto-text placeholders: resolve {{kpi}} to latest values."""

from __future__ import annotations

import re
from typing import Any


def resolve_placeholders(text: str, values: dict[str, Any]) -> str:
    def replacer(m):
        key = m.group(1).strip()
        if key in values:
            return str(values[key])
        return m.group(0)
    return re.sub(r"\{\{\s*([\w.]+)\s*\}\}", replacer, text)


def resolve_all(text: str, values: dict[str, Any]) -> str:
    return resolve_placeholders(text, values)
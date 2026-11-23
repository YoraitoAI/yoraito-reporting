"""Evidence pack export using yoraito_core.evidence (shared primitive)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from yoraito_core.evidence import EvidencePack


def build_evidence_pack(tool: str, version: str, files: dict[str, bytes],
                       records: list[dict] | None = None, meta: dict | None = None,
                       output: str | Path = "evidence.zip", key: bytes | None = None) -> Path:
    pack = EvidencePack(tool=tool, version=version, meta=meta or {})
    for name, content in (files or {}).items():
        pack.add_bytes(name, content)
    for rec in (records or []):
        pack.record(rec.get("kind", "record"), rec.get("subject", ""), rec.get("payload"))
    return pack.write(output, key=key)


def verify(path: str | Path, key: bytes | None = None) -> dict:
    return EvidencePack.verify(path, key=key)
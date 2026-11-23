"""Where yoraito-reporting keeps its files."""

from __future__ import annotations

import os
from pathlib import Path

from yoraito_core.paths import app_dir, storage_root


def data_root() -> Path:
    env = os.environ.get("YORAITO_REPORTING_HOME")
    if env:
        path = Path(env)
        path.mkdir(parents=True, exist_ok=True)
        return path
    return app_dir("reporting")


def events_path() -> Path:
    return data_root() / "events.jsonl"


def snapshot_root() -> Path:
    env = os.environ.get("YORAITO_REPORTING_HOME")
    if env:
        path = Path(env) / "storage"
        path.mkdir(parents=True, exist_ok=True)
        return path
    return storage_root()
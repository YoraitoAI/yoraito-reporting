"""Atomic file replacement that survives Windows briefly holding the target open (antivirus, indexer, a reader mid-open)."""

from __future__ import annotations

import os
import time
from pathlib import Path


def replace(tmp: Path, target: Path, tries: int = 8) -> None:
    for attempt in range(tries):
        try:
            os.replace(tmp, target)
            return
        except PermissionError:
            if attempt == tries - 1:
                try:
                    tmp.unlink()
                except OSError:
                    pass
                raise
            time.sleep(0.02 * (attempt + 1))

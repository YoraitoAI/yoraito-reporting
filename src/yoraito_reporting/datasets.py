"""Saved report datasets: what the app opens on.

Each dataset is one report's data (lines, optional trial balance, balance sheet, FX lines ...) saved as a JSON file so the app
is never an empty page: the first start seeds a sample dataset, and people can save their own, switch between them and delete
the ones they no longer need. One dataset is *active*; it is what everyone sees.

Pure standard library; files are written atomically.
"""

from __future__ import annotations

import json
import os
import re
import threading
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

from .atomic import replace

_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,59}$")


class DatasetError(ValueError):
    pass


def slugify(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (title or "").lower()).strip("-")[:40] or "dataset"


class DatasetStore:
    def __init__(self, root: Path) -> None:
        self.dir = Path(root) / "datasets"
        self._lock = threading.RLock()

    # -- files -----------------------------------------------------------------------------------------------

    def _path(self, dataset_id: str) -> Path:
        if not _ID.match(dataset_id or ""):
            raise DatasetError("Dataset id may use lowercase letters, digits and dashes (max 60).")
        return self.dir / f"{dataset_id}.json"

    def _write(self, path: Path, payload: Any) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f"{path.name}.{uuid.uuid4().hex}.tmp")          # unique, so two writers never share a temp file
        tmp.write_text(json.dumps(payload, indent=1, default=str), encoding="utf-8")
        replace(tmp, path)

    def _active_file(self) -> Path:
        return self.dir / "_active.json"

    # -- reading ---------------------------------------------------------------------------------------------

    def get(self, dataset_id: str) -> dict:
        try:
            return json.loads(self._path(dataset_id).read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise DatasetError(f"No dataset {dataset_id!r}.") from None

    def list(self) -> list[dict]:
        out = []
        for p in sorted(self.dir.glob("*.json")) if self.dir.exists() else []:
            if p.name.startswith("_"):
                continue
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
                data = d.get("data") or {}
                out.append({"id": d["id"], "title": d.get("title", d["id"]), "updated_at": d.get("updated_at"), "demo": bool(d.get("demo")),
                            "lines": len(data.get("lines") or []), "months": data.get("months") or []})
            except (OSError, ValueError, KeyError):
                continue                       # a damaged file must not take the whole list down
        return sorted(out, key=lambda x: x.get("updated_at") or "", reverse=True)

    def active_id(self) -> str | None:
        try:
            aid = json.loads(self._active_file().read_text(encoding="utf-8")).get("id")
        except (OSError, ValueError):
            aid = None
        return aid if aid and self._path(aid).exists() else None

    # -- writing ---------------------------------------------------------------------------------------------

    def save(self, dataset_id: str, data: dict, title: str | None = None, demo: bool = False) -> dict:
        with self._lock:
            path = self._path(dataset_id)
            previous = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
            stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
            prev = previous.get("updated_at") or ""
            if prev and stamp <= prev:          # same clock tick (Windows) still gets a strictly newer stamp
                try:
                    stamp = (datetime.strptime(prev, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc)
                             + timedelta(microseconds=1)).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
                except ValueError:
                    pass
            record = {"id": dataset_id, "title": (title or data.get("title") or previous.get("title") or dataset_id)[:120],
                      "demo": bool(demo),          # only the seeded sample is "demo"; saving over it makes it the user's own
                      "updated_at": stamp, "data": data}
            self._write(path, record)
            return record

    def create(self, title: str, data: dict) -> dict:
        with self._lock:
            base, n, dataset_id = slugify(title), 1, slugify(title)
            while self._path(dataset_id).exists():
                n += 1
                dataset_id = f"{base[:36]}-{n}"
            return self.save(dataset_id, data, title=title)

    def activate(self, dataset_id: str) -> None:
        with self._lock:
            self.get(dataset_id)
            self._write(self._active_file(), {"id": dataset_id})

    def delete(self, dataset_id: str) -> None:
        with self._lock:
            self.get(dataset_id)
            if dataset_id == self.active_id():
                raise DatasetError("This is the active dataset: make another one active first.")
            if len(self.list()) <= 1:
                raise DatasetError("Keep at least one dataset.")
            self._path(dataset_id).unlink()

    def ensure_seeded(self, sample: Callable[[], dict]) -> str:
        """Make sure there is an active dataset: seed the sample on the very first start. Returns the active id."""
        with self._lock:
            active = self.active_id()
            if active:
                return active
            existing = self.list()
            if existing:
                self.activate(existing[0]["id"])
                return existing[0]["id"]
            data = sample()
            self.save("sample", data, title=f"{data.get('client_name', 'Sample')} (sample data)", demo=True)
            self.activate("sample")
            return "sample"

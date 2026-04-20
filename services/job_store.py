from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any, Optional

from services.logger import get_logger

logger = get_logger(__name__)


class JsonJobStore:
    """
    FIFO job queue persisted as JSON on disk.
    Uses a process-local lock and atomic replace for writes.
    """

    def __init__(self, path: str | Path):
        self._path = Path(path)
        self._lock = threading.Lock()

    def _default_state(self) -> dict[str, Any]:
        return {"queue": []}

    def _load(self) -> dict[str, Any]:
        if not self._path.exists():
            return self._default_state()
        try:
            with open(self._path, encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError) as exc:
            logger.warning("Job store read failed, resetting: %s", exc)
            return self._default_state()
        if not isinstance(data, dict):
            return self._default_state()
        q = data.get("queue")
        if not isinstance(q, list):
            data["queue"] = []
        return data

    def _save(self, data: dict[str, Any]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(self._path.suffix + ".tmp")
        payload = json.dumps(data, ensure_ascii=False, indent=2)
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(payload)
        tmp.replace(self._path)

    def push(self, item: dict[str, Any]) -> None:
        with self._lock:
            data = self._load()
            data.setdefault("queue", []).append(item)
            self._save(data)

    def pop(self) -> Optional[dict[str, Any]]:
        with self._lock:
            data = self._load()
            q = data.setdefault("queue", [])
            if not q:
                return None
            job = q.pop(0)
            self._save(data)
            return job

    def peek_all(self) -> list[dict[str, Any]]:
        """Read-only snapshot of queued jobs (for debugging/tests)."""
        with self._lock:
            data = self._load()
            return list(data.get("queue", []))

    def pop_blocking(self, timeout_sec: int) -> Optional[dict[str, Any]]:
        """Poll disk queue until a job appears or timeout elapses (single-machine only)."""
        deadline = time.monotonic() + float(timeout_sec)
        while True:
            job = self.pop()
            if job is not None:
                return job
            if time.monotonic() >= deadline:
                return None
            time.sleep(0.25)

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
    Supports job recovery and dead letter queue.
    """

    def __init__(self, path: str | Path):
        self._path = Path(path)
        self._lock = threading.Lock()
        self._dlq_path = Path(path).parent / "jobs_dlq.json"

    def _default_state(self) -> dict[str, Any]:
        return {"queue": [], "processing": []}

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
        if not isinstance(data.get("queue"), list):
            data["queue"] = []
        if not isinstance(data.get("processing"), list):
            data["processing"] = []
        return data

    def _save(self, data: dict[str, Any]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(self._path.suffix + ".tmp")
        payload = json.dumps(data, ensure_ascii=False, indent=2)
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(payload)
        tmp.replace(self._path)

    def _load_dlq(self) -> list[dict[str, Any]]:
        if not self._dlq_path.exists():
            return []
        try:
            with open(self._dlq_path, encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, list) else []
        except (json.JSONDecodeError, OSError):
            return []

    def _save_dlq(self, items: list[dict[str, Any]]) -> None:
        self._dlq_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._dlq_path.with_suffix(self._dlq_path.suffix + ".tmp")
        payload = json.dumps(items, ensure_ascii=False, indent=2)
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(payload)
        tmp.replace(self._dlq_path)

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
            # Track job as processing
            data.setdefault("processing", []).append(job)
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

    def update_job(self, job: dict[str, Any]) -> None:
        """Update job status in the store (e.g., after completion)."""
        with self._lock:
            data = self._load()
            processing = data.setdefault("processing", [])
            # Remove from processing list
            data["processing"] = [j for j in processing if j.get("id") != job.get("id")]
            self._save(data)

    def recover_stuck_jobs(self, timeout_sec: int) -> list[dict[str, Any]]:
        """Recover jobs stuck in processing state (not updated for timeout_sec)."""
        now = time.time()
        recovered = []
        with self._lock:
            data = self._load()
            processing = data.get("processing", [])
            to_recover = []

            for job in processing:
                started_at = job.get("started_at")
                if started_at and (now - float(started_at)) > timeout_sec:
                    to_recover.append(job)

            if to_recover:
                # Move back to queue
                data["processing"] = [j for j in processing if j not in to_recover]
                data.setdefault("queue", []).extend(to_recover)
                self._save(data)
                recovered = to_recover

        return recovered

    def move_to_dlq(self, job: dict[str, Any]) -> None:
        """Move job to dead letter queue."""
        with self._lock:
            dlq = self._load_dlq()
            dlq.append(job)
            self._save_dlq(dlq)
            logger.info(
                {
                    "event": "job_moved_to_dlq",
                    "job_id": job.get("id"),
                    "error": job.get("error"),
                }
            )


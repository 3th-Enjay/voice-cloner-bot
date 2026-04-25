from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any

from config.settings import settings
from services.logger import get_logger

logger = get_logger(__name__)


class MetricsStore:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._data: dict[str, Any] = {
            "total_jobs": 0,
            "successful_jobs": 0,
            "failed_jobs": 0,
            "retried_jobs": 0,
            "stuck_jobs_recovered": 0,
            "avg_processing_time": 0.0,
            "avg_delivery_time": 0.0,
            "avg_queue_wait_time": 0.0,
            "processing_samples": 0,
            "delivery_samples": 0,
            "queue_wait_samples": 0,
        }
        self._last_dump = 0.0

    def incr(self, key: str, amount: int = 1) -> None:
        with self._lock:
            self._data[key] = int(self._data.get(key, 0)) + amount
            self._maybe_dump_locked()

    def observe_processing_time(self, duration_sec: float) -> None:
        self._observe_average("avg_processing_time", "processing_samples", duration_sec)

    def observe_delivery_time(self, duration_sec: float) -> None:
        self._observe_average("avg_delivery_time", "delivery_samples", duration_sec)

    def observe_queue_wait_time(self, duration_sec: float) -> None:
        self._observe_average("avg_queue_wait_time", "queue_wait_samples", duration_sec)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return dict(self._data)

    def log_snapshot(self) -> None:
        snap = self.snapshot()
        logger.info(
            {
                "event": "metrics_snapshot",
                "job_id": None,
                "total_jobs": snap["total_jobs"],
                "successful_jobs": snap["successful_jobs"],
                "failed_jobs": snap["failed_jobs"],
                "retried_jobs": snap["retried_jobs"],
                "stuck_jobs_recovered": snap["stuck_jobs_recovered"],
                "avg_processing_time": round(float(snap["avg_processing_time"]), 3),
                "avg_delivery_time": round(float(snap["avg_delivery_time"]), 3),
                "avg_queue_wait_time": round(float(snap["avg_queue_wait_time"]), 3),
            }
        )

    def _observe_average(self, avg_key: str, sample_key: str, duration_sec: float) -> None:
        with self._lock:
            samples = int(self._data.get(sample_key, 0)) + 1
            current = float(self._data.get(avg_key, 0.0))
            self._data[sample_key] = samples
            self._data[avg_key] = current + ((duration_sec - current) / samples)
            self._maybe_dump_locked()

    def _maybe_dump_locked(self) -> None:
        if not settings.metrics_dump_path or settings.metrics_dump_interval_sec <= 0:
            return
        now = time.time()
        if now - self._last_dump < settings.metrics_dump_interval_sec:
            return
        path = Path(settings.metrics_dump_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self._data, indent=2), encoding="utf-8")
        self._last_dump = now


metrics = MetricsStore()

from __future__ import annotations

import json
import time
from typing import Any, Optional

import redis

from services.logger import get_logger

logger = get_logger(__name__)


class RedisJobQueue:
    """
    Multi-process-safe queue using Redis lists with processing list for recovery.
    - Main queue (LPUSH/RPOP): FIFO order
    - Processing list: tracks jobs in-flight
    - DLQ: dead letter queue for failed jobs
    """

    def __init__(
        self,
        url: str,
        key: str,
        *,
        client: Optional[redis.Redis] = None,
    ):
        self._key = key
        self._processing_key = f"{key}:processing"
        self._dlq_key = f"{key}:dlq"
        self._client = client or redis.from_url(url, decode_responses=True)

    def push(self, item: dict[str, Any]) -> None:
        payload = json.dumps(item, ensure_ascii=False)
        self._client.rpush(self._key, payload)

    def pop(self) -> Optional[dict[str, Any]]:
        raw = self._client.lpop(self._key)
        if raw is None:
            return None
        try:
            job = json.loads(raw)
            # Track as processing
            self._client.rpush(self._processing_key, raw)
            return job
        except json.JSONDecodeError as exc:
            logger.error("Bad JSON in Redis queue, dropping message: %s", exc)
            return None

    def pop_blocking(self, timeout_sec: int) -> Optional[dict[str, Any]]:
        """
        Blocking pop suitable for dedicated worker processes.
        `timeout_sec`: max seconds to wait (Redis BRPOP); use 0 to block indefinitely.
        """
        timeout = max(0, int(timeout_sec))
        result = self._client.brpop(self._key, timeout=timeout)
        if result is None:
            return None
        _, raw = result
        try:
            job = json.loads(raw)
            # Track as processing
            self._client.rpush(self._processing_key, raw)
            return job
        except json.JSONDecodeError as exc:
            logger.error("Bad JSON in Redis queue, dropping message: %s", exc)
            return None

    def peek_all(self) -> list[dict[str, Any]]:
        raw_items = self._client.lrange(self._key, 0, -1)
        out: list[dict[str, Any]] = []
        for raw in raw_items:
            try:
                out.append(json.loads(raw))
            except json.JSONDecodeError:
                continue
        return out

    def update_job(self, job: dict[str, Any]) -> None:
        """Remove job from processing list after completion."""
        job_id = job.get("id")
        if not job_id:
            return
        # Get all processing jobs and remove the one matching this ID
        processing = self._client.lrange(self._processing_key, 0, -1)
        for raw in processing:
            try:
                item = json.loads(raw)
                if item.get("id") == job_id:
                    self._client.lrem(self._processing_key, 0, raw)
                    break
            except json.JSONDecodeError:
                continue

    def recover_stuck_jobs(self, timeout_sec: int) -> list[dict[str, Any]]:
        """Recover jobs stuck in processing (not updated for timeout_sec)."""
        now = time.time()
        recovered = []

        processing = self._client.lrange(self._processing_key, 0, -1)
        for raw in processing:
            try:
                job = json.loads(raw)
                started_at = job.get("started_at")
                if started_at and (now - float(started_at)) > timeout_sec:
                    # Move back to queue
                    self._client.rpush(self._key, raw)
                    self._client.lrem(self._processing_key, 0, raw)
                    recovered.append(job)
            except json.JSONDecodeError:
                continue

        return recovered

    def move_to_dlq(self, job: dict[str, Any]) -> None:
        """Move job to dead letter queue."""
        payload = json.dumps(job, ensure_ascii=False)
        self._client.rpush(self._dlq_key, payload)
        # Remove from processing
        job_id = job.get("id")
        if job_id:
            processing = self._client.lrange(self._processing_key, 0, -1)
            for raw in processing:
                try:
                    item = json.loads(raw)
                    if item.get("id") == job_id:
                        self._client.lrem(self._processing_key, 0, raw)
                        break
                except json.JSONDecodeError:
                    continue
        logger.info(
            {
                "event": "job_moved_to_dlq",
                "job_id": job.get("id"),
                "error": job.get("error"),
            }
        )


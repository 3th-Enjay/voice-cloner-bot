import time
from typing import Any, Optional, Protocol, runtime_checkable
from uuid import uuid4

from config.settings import settings
from services.job_store import JsonJobStore
from services.redis_queue import RedisJobQueue
from services.logger import get_logger

logger = get_logger(__name__)


@runtime_checkable
class QueueBackend(Protocol):
    def push(self, item: dict[str, Any]) -> None: ...

    def pop(self) -> Optional[dict[str, Any]]: ...

    def pop_blocking(self, timeout_sec: int) -> Optional[dict[str, Any]]: ...

    def recover_stuck_jobs(self, timeout_sec: int) -> list[dict[str, Any]]: ...

    def update_job(self, job: dict[str, Any]) -> None: ...

    def move_to_dlq(self, job: dict[str, Any]) -> None: ...


_backend: Optional[QueueBackend] = None


def reset_queue_backend() -> None:
    global _backend
    _backend = None


def get_queue_backend() -> QueueBackend:
    global _backend
    if _backend is None:
        backend = settings.queue_backend
        if backend == "redis":
            _backend = RedisJobQueue(settings.redis_url, settings.redis_queue_key)
        else:
            if backend != "json":
                logger.warning("Unknown QUEUE_BACKEND=%s, falling back to json", backend)
            _backend = JsonJobStore(settings.job_store_path)
    return _backend


def enqueue_job(item: dict[str, Any]) -> None:
    get_queue_backend().push(item)


def dequeue_job() -> Optional[dict[str, Any]]:
    return get_queue_backend().pop()


def dequeue_job_blocking(timeout_sec: int) -> Optional[dict[str, Any]]:
    return get_queue_backend().pop_blocking(timeout_sec)


def update_job(job: dict[str, Any]) -> None:
    """Persist job state changes back to the store."""
    get_queue_backend().update_job(job)


def move_to_dlq(job: dict[str, Any]) -> None:
    """Move job to dead letter queue after retries exhausted."""
    get_queue_backend().move_to_dlq(job)


def recover_stuck_jobs(timeout_sec: int) -> list[dict[str, Any]]:
    """Recover jobs stuck in processing state."""
    return get_queue_backend().recover_stuck_jobs(timeout_sec)


def prepare_job(item: dict[str, Any]) -> dict[str, Any]:
    """Prepare a new job with canonical schema."""
    now = time.time()
    prepared = dict(item)
    prepared.setdefault("id", uuid4().hex)
    prepared.setdefault("status", "queued")
    prepared.setdefault("retries", 0)
    prepared.setdefault("created_at", now)
    prepared.setdefault("updated_at", now)
    prepared.setdefault("started_at", None)
    prepared.setdefault("finished_at", None)
    prepared.setdefault("delivered", False)
    prepared.setdefault("delivery_duration_sec", None)
    prepared.pop("error", None)
    prepared.pop("result", None)
    return prepared


def mark_processing(job: dict[str, Any]) -> dict[str, Any]:
    """Mark job as currently processing."""
    now = time.time()
    updated = dict(job)
    updated["status"] = "processing"
    updated["started_at"] = now
    updated["updated_at"] = now
    return updated


def mark_done(job: dict[str, Any], result_path: str) -> dict[str, Any]:
    """Mark job as successfully completed."""
    now = time.time()
    updated = dict(job)
    updated["status"] = "done"
    updated["result"] = result_path
    updated["finished_at"] = now
    updated["updated_at"] = now
    updated.pop("error", None)
    return updated


def mark_failed(job: dict[str, Any], error: str) -> dict[str, Any]:
    """Mark job as failed with error message."""
    now = time.time()
    updated = dict(job)
    updated["status"] = "failed"
    updated["error"] = error
    updated["finished_at"] = now
    updated["updated_at"] = now
    return updated


def mark_delivered(job: dict[str, Any], delivery_duration_sec: float = 0) -> dict[str, Any]:
    """Mark job as successfully delivered to Telegram."""
    now = time.time()
    updated = dict(job)
    updated["delivered"] = True
    updated["delivery_duration_sec"] = delivery_duration_sec
    updated["updated_at"] = now
    return updated


def should_retry(job: dict[str, Any]) -> bool:
    """Check if job should be retried."""
    retries = int(job.get("retries", 0))
    max_retries = int(job.get("max_retries", settings.worker_max_retries))
    return retries < max_retries


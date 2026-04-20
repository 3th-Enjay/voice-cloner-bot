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


def prepare_job(item: dict[str, Any]) -> dict[str, Any]:
    prepared = dict(item)
    prepared.setdefault("job_id", uuid4().hex)
    prepared.setdefault("status", "queued")
    prepared.setdefault("attempts", 0)
    prepared.setdefault("max_retries", 2)
    prepared.pop("error", None)
    return prepared


def mark_running(job: dict[str, Any]) -> dict[str, Any]:
    updated = dict(job)
    updated["status"] = "running"
    updated["attempts"] = int(updated.get("attempts", 0)) + 1
    return updated


def mark_done(job: dict[str, Any], result_audio: str) -> dict[str, Any]:
    updated = dict(job)
    updated["status"] = "done"
    updated["result_audio"] = result_audio
    updated.pop("error", None)
    return updated


def mark_failed(job: dict[str, Any], error: str) -> dict[str, Any]:
    updated = dict(job)
    updated["status"] = "failed"
    updated["error"] = error
    return updated


def should_retry(job: dict[str, Any]) -> bool:
    attempts = int(job.get("attempts", 0))
    max_retries = int(job.get("max_retries", 2))
    return attempts <= max_retries

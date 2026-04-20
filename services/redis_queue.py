from __future__ import annotations

import json
from typing import Any, Optional

import redis

from services.logger import get_logger

logger = get_logger(__name__)


class RedisJobQueue:
    """
    Multi-process-safe FIFO queue using Redis lists.
    Push: RPUSH (tail), Pop: LPOP (head) -> FIFO order.
    """

    def __init__(
        self,
        url: str,
        key: str,
        *,
        client: Optional[redis.Redis] = None,
    ):
        self._key = key
        self._client = client or redis.from_url(url, decode_responses=True)

    def push(self, item: dict[str, Any]) -> None:
        payload = json.dumps(item, ensure_ascii=False)
        self._client.rpush(self._key, payload)

    def pop(self) -> Optional[dict[str, Any]]:
        raw = self._client.lpop(self._key)
        if raw is None:
            return None
        try:
            return json.loads(raw)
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
            return json.loads(raw)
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

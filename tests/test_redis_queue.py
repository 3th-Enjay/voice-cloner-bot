import json

from services.redis_queue import RedisJobQueue


class _FakeRedis:
    def __init__(self) -> None:
        self._lists: dict[str, list[str]] = {}

    def rpush(self, key: str, value: str) -> int:
        self._lists.setdefault(key, []).append(value)
        return len(self._lists[key])

    def lpop(self, key: str) -> str | None:
        lst = self._lists.get(key, [])
        if not lst:
            return None
        return lst.pop(0)

    def brpop(self, key: str, timeout: int = 0) -> tuple[str, str] | None:
        val = self.lpop(key)
        if val is None:
            return None
        return (key, val)

    def lrange(self, key: str, start: int, end: int) -> list[str]:
        lst = self._lists.get(key, [])
        if end == -1:
            return lst[start:]
        return lst[start : end + 1]


def test_redis_queue_fifo():
    fake = _FakeRedis()
    q = RedisJobQueue("redis://unused", "jobs", client=fake)
    q.push({"a": 1})
    q.push({"a": 2})
    assert q.pop() == {"a": 1}
    assert q.pop() == {"a": 2}
    assert q.pop() is None


def test_redis_queue_blocking_pop():
    fake = _FakeRedis()
    q = RedisJobQueue("redis://unused", "jobs", client=fake)
    fake.rpush("jobs", json.dumps({"x": "y"}))
    assert q.pop_blocking(1) == {"x": "y"}


def test_redis_queue_invalid_json_dropped():
    fake = _FakeRedis()
    q = RedisJobQueue("redis://unused", "jobs", client=fake)
    fake.rpush("jobs", "not-json")
    assert q.pop() is None

from collections.abc import Callable
from typing import Any, Optional


class Worker:
    def __init__(self, queue):
        self.queue = queue

    def run_once(self, process_fn: Optional[Callable[[dict[str, Any]], Any]] = None):
        job = self.queue.pop()
        if not job:
            return None
        if process_fn is None:
            return job
        return process_fn(job)

    def run_batch(self, process_fn: Callable[[dict[str, Any]], Any], limit: int = 10) -> list[Any]:
        results = []
        for _ in range(limit):
            result = self.run_once(process_fn=process_fn)
            if result is None:
                break
            results.append(result)
        return results


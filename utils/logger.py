from __future__ import annotations

from typing import Any


def log_event(event: str, **fields: Any) -> None:
    payload = {"event": event, **fields}
    print(payload, flush=True)


def log_error(event: str, error: Exception | str, **fields: Any) -> None:
    payload = {"event": event, "error": str(error), **fields}
    print(payload, flush=True)

from __future__ import annotations

import asyncio
from typing import Any

from config.settings import settings


user_langs: dict[int, str] = {}
pending_jobs: dict[str, dict[str, Any]] = {}


def get_user_lang(user_id: int) -> str:
    return user_langs.get(user_id, settings.default_target_lang)


def set_user_lang(user_id: int, code: str) -> None:
    user_langs[user_id] = code


def remember_job(job_id: str, data: dict[str, Any]) -> None:
    pending_jobs[job_id] = data


def get_job(job_id: str) -> dict[str, Any] | None:
    return pending_jobs.get(job_id)


def pop_job(job_id: str) -> dict[str, Any] | None:
    return pending_jobs.pop(job_id, None)


def set_progress_task(job_id: str, task: asyncio.Task[Any]) -> None:
    job = pending_jobs.get(job_id)
    if not job:
        return
    job["progress_task"] = task


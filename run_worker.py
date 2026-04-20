"""
Dedicated worker process for multi-process deployments.

Set QUEUE_BACKEND=redis and run one or more workers alongside the bot.
Disable the bot's inline poller with ENABLE_INLINE_WORKER=0 to avoid double-processing.
"""

from __future__ import annotations

import asyncio
import sys

from telegram import Bot

from config.settings import settings
from services.logger import get_logger
from services.pipeline_runtime import process_job
from services.queue import (
    dequeue_job_blocking,
    enqueue_job,
    mark_done,
    mark_failed,
    mark_running,
    should_retry,
)

logger = get_logger(__name__)


async def _handle_failure(bot: Bot, job: dict, err_msg: str) -> None:
    job = mark_failed(job, err_msg)
    chat_id = job.get("chat_id")
    if should_retry(job):
        job["status"] = "queued"
        enqueue_job(job)
        if chat_id:
            await bot.send_message(chat_id=chat_id, text="Temporary issue, retrying...")
        return
    if chat_id:
        await bot.send_message(chat_id=chat_id, text=f"Processing failed: {job['error']}")


async def run_one_job(bot: Bot, job: dict) -> None:
    job = mark_running(job)
    chat_id = job.get("chat_id")
    if not chat_id:
        return

    try:
        result_audio = await asyncio.wait_for(
            asyncio.to_thread(process_job, job),
            timeout=settings.worker_timeout_sec,
        )
        job = mark_done(job, result_audio)
        with open(result_audio, "rb") as audio_file:
            await bot.send_voice(chat_id=chat_id, voice=audio_file)
        logger.info("Job %s completed", job.get("job_id"))
    except asyncio.TimeoutError:
        await _handle_failure(
            bot,
            job,
            f"Timed out after {settings.worker_timeout_sec}s",
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("Worker job failed: %s", exc)
        await _handle_failure(bot, job, str(exc))


async def main() -> None:
    if settings.queue_backend != "redis":
        logger.error("run_worker.py requires QUEUE_BACKEND=redis")
        sys.exit(1)
    if not settings.telegram_bot_token:
        logger.error("TELEGRAM_BOT_TOKEN is not set")
        sys.exit(1)

    bot = Bot(token=settings.telegram_bot_token)
    logger.info(
        "External worker online (Redis key=%s, brpop_timeout=%ss)",
        settings.redis_queue_key,
        settings.redis_brpop_timeout,
    )

    while True:
        job = await asyncio.to_thread(
            dequeue_job_blocking,
            settings.redis_brpop_timeout,
        )
        if job is None:
            continue
        await run_one_job(bot, job)


if __name__ == "__main__":
    asyncio.run(main())

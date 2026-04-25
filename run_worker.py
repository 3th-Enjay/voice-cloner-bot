"""
Dedicated worker process for multi-process deployments.

Set QUEUE_BACKEND=redis and run one or more workers alongside the bot.
Disable the bot's inline poller with ENABLE_INLINE_WORKER=0 to avoid double-processing.
"""

from __future__ import annotations

import asyncio
import sys
import time

from telegram import Bot

from config.settings import settings
from services.logger import get_logger
from services.metrics import metrics
from services.pipeline_runtime import process_job
from services.queue import (
    dequeue_job_blocking,
    enqueue_job,
    mark_delivered,
    mark_done,
    mark_failed,
    mark_processing,
    should_retry,
    update_job,
)

logger = get_logger(__name__)


async def _handle_failure(bot: Bot, job: dict, err_msg: str) -> None:
    job = mark_failed(job, err_msg)
    chat_id = job.get("chat_id")
    job_id = job.get("id", "unknown")

    if should_retry(job):
        job["retries"] = int(job.get("retries", 0)) + 1
        job["status"] = "queued"
        enqueue_job(job)
        metrics.incr("retried_jobs")
        logger.info(
            {
                "event": "job_retry",
                "job_id": job_id,
                "chat_id": chat_id,
                "retries": job["retries"],
            }
        )
        if chat_id:
            await bot.send_message(chat_id=chat_id, text="Temporary issue, retrying...")
        return

    # No more retries - job failed permanently
    metrics.incr("failed_jobs")
    logger.info(
        {
            "event": "job_failed_exhausted_retries",
            "job_id": job_id,
            "chat_id": chat_id,
            "error": err_msg,
        }
    )

    if chat_id:
        await bot.send_message(chat_id=chat_id, text=f"Processing failed: {job['error']}")


async def run_one_job(bot: Bot, job: dict) -> None:
    job_id = job.get("id", "unknown")
    chat_id = job.get("chat_id")
    started_at = job.get("created_at", time.time())

    # Mark as processing
    job = mark_processing(job)
    update_job(job)
    metrics.incr("total_jobs")

    logger.info(
        {
            "event": "job_started",
            "job_id": job_id,
            "chat_id": chat_id,
        }
    )

    if not chat_id:
        logger.error(
            {
                "event": "job_missing_chat_id",
                "job_id": job_id,
            }
        )
        return

    try:
        result_audio = await asyncio.wait_for(
            asyncio.to_thread(process_job, job),
            timeout=settings.worker_timeout_sec,
        )
        job = mark_done(job, result_audio)
        processing_duration = time.time() - (job.get("started_at") or time.time())
        metrics.observe_processing_time(processing_duration)
        metrics.incr("successful_jobs")

        logger.info(
            {
                "event": "job_completed",
                "job_id": job_id,
                "chat_id": chat_id,
                "duration_sec": round(processing_duration, 2),
                "result": result_audio,
            }
        )

        # Send voice
        delivery_start = time.time()
        with open(result_audio, "rb") as audio_file:
            await bot.send_voice(chat_id=chat_id, voice=audio_file)

        delivery_duration = time.time() - delivery_start
        metrics.observe_delivery_time(delivery_duration)

        job = mark_delivered(job, delivery_duration)
        update_job(job)

        logger.info(
            {
                "event": "delivery_success",
                "job_id": job_id,
                "chat_id": chat_id,
                "delivery_duration_sec": round(delivery_duration, 2),
            }
        )

    except asyncio.TimeoutError:
        await _handle_failure(
            bot,
            job,
            f"Timed out after {settings.worker_timeout_sec}s",
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception(
            {
                "event": "job_error",
                "job_id": job_id,
                "chat_id": chat_id,
                "error": str(exc),
            }
        )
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
        {
            "event": "worker_started",
            "queue_backend": settings.queue_backend,
            "redis_key": settings.redis_queue_key,
            "brpop_timeout": settings.redis_brpop_timeout,
        }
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

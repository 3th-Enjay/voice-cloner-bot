import asyncio
import time
from pathlib import Path
from typing import Any, Callable, Optional

from config.settings import settings
from services.logger import get_logger
from services.metrics import metrics
from services.queue import (
    dequeue_job,
    enqueue_job,
    mark_delivered,
    mark_done,
    mark_failed,
    mark_processing,
    move_to_dlq,
    should_retry,
    update_job,
)

logger = get_logger(__name__)


class Worker:
    """
    Robust worker that processes voice pipeline jobs with:
    - Proper error handling and recovery
    - Retry logic with configurable limits
    - Dead letter queue for failed jobs
    - File cleanup (input + temp)
    - Metrics tracking
    - Structured logging
    """

    def __init__(
        self,
        queue: Any = None,
        bot: Any = None,
        process_fn: Optional[Callable[[dict[str, Any]], str]] = None,
    ):
        """
        Args:
            queue: Queue backend (for testing, real worker uses global queue.get_queue_backend())
            bot: Telegram bot instance (for testing/delivery)
            process_fn: Optional custom process function (for testing)
        """
        self.queue = queue
        self.bot = bot
        self.process_fn = process_fn

    async def run_once(self) -> Optional[dict[str, Any]]:
        """Dequeue and process one job asynchronously."""
        job = self.queue.pop() if self.queue else dequeue_job()
        if not job:
            return None

        job_id = job.get("id", "unknown")
        chat_id = job.get("chat_id")
        audio_path = job.get("audio")

        # Log job received
        logger.info(
            {
                "event": "job_received",
                "job_id": job_id,
                "chat_id": chat_id,
            }
        )

        metrics.incr("total_jobs")

        # Mark as processing
        job = mark_processing(job)
        if self.queue:
            self.queue.update(job) if hasattr(self.queue, "update") else None
        else:
            update_job(job)

        logger.info(
            {
                "event": "job_started",
                "job_id": job_id,
                "chat_id": chat_id,
            }
        )

        # Calculate queue wait time
        created_at = job.get("created_at")
        started_at = job.get("started_at")
        if created_at and started_at:
            queue_wait = started_at - created_at
            metrics.observe_queue_wait_time(queue_wait)

        # Process the job
        result_path = None
        transcript_text = None
        translated_text = None
        error_msg = None

        try:
            # Run pipeline with timeout
            timeout_sec = settings.worker_timeout_sec
            if self.process_fn:
                # For testing
                process_result = await asyncio.wait_for(
                    asyncio.to_thread(self.process_fn, job),
                    timeout=timeout_sec,
                )
            else:
                from services.pipeline_runtime import process_job

                process_result = await asyncio.wait_for(
                    asyncio.to_thread(process_job, job),
                    timeout=timeout_sec,
                )

            if isinstance(process_result, dict):
                result_path = process_result.get("audio_path")
                transcript_text = process_result.get("transcript")
                translated_text = process_result.get("translated_text")
            else:
                result_path = process_result

            # Mark as done and delivered
            job = mark_done(job, result_path)
            if transcript_text:
                job["transcript"] = transcript_text
            if translated_text:
                job["translated_text"] = translated_text
            processing_duration = time.time() - started_at if started_at else 0
            metrics.observe_processing_time(processing_duration)
            metrics.incr("successful_jobs")

            logger.info(
                {
                    "event": "job_completed",
                    "job_id": job_id,
                    "chat_id": chat_id,
                    "duration_sec": round(processing_duration, 2),
                    "result": result_path,
                }
            )

            # Try to deliver to Telegram
            if self.bot and chat_id:
                if translated_text and not result_path:
                    await self._deliver_translation(chat_id, translated_text)
                elif transcript_text and settings.send_transcription_text:
                    await self._deliver_transcript(chat_id, transcript_text)
                if result_path:
                    await self._deliver_voice(job, chat_id, result_path)
                else:
                    delivery_duration = 0
                    job = mark_delivered(job, delivery_duration)
            elif result_path:
                # Mark as delivered even without bot (for testing)
                delivery_duration = 0
                job = mark_delivered(job, delivery_duration)

            # Cleanup
            if audio_path:
                self._cleanup_file(audio_path)
            if result_path:
                # Keep result for a bit in case of requery, but mark for cleanup
                pass

            if self.queue:
                self.queue.acked.append(job) if hasattr(self.queue, "acked") else None
            else:
                update_job(job)

            return job

        except asyncio.TimeoutError as exc:
            error_msg = f"Timed out after {settings.worker_timeout_sec}s"
            await self._handle_failure(job, chat_id, error_msg, "timeout")
            return job
        except Exception as exc:
            error_msg = str(exc)
            await self._handle_failure(job, chat_id, error_msg, "exception")
            return job

    async def _deliver_transcript(self, chat_id: int, transcript_text: str) -> None:
        clean_text = " ".join(transcript_text.strip().split())
        if not clean_text:
            return
        await self.bot.send_message(chat_id=chat_id, text=f"Transcript: {clean_text}")

    async def _deliver_translation(self, chat_id: int, translated_text: str) -> None:
        clean_text = " ".join(translated_text.strip().split())
        if not clean_text:
            return
        await self.bot.send_message(chat_id=chat_id, text=f"English text: {clean_text}")

    async def _handle_failure(
        self, job: dict[str, Any], chat_id: Optional[int], error_msg: str, error_type: str
    ) -> None:
        """Handle job failure with retry logic."""
        job_id = job.get("id", "unknown")

        # Mark as failed
        job = mark_failed(job, error_msg)
        retries = job.get("retries", 0)
        job["retries"] = retries + 1

        logger.info(
            {
                "event": "job_failed",
                "job_id": job_id,
                "chat_id": chat_id,
                "error": error_msg,
                "error_type": error_type,
                "retries": retries,
            }
        )

        # Check if we should retry
        if should_retry(job):
            # Requeue
            job["status"] = "queued"
            if self.queue:
                self.queue.requeue(job) if hasattr(self.queue, "requeue") else self.queue.push(job)
            else:
                enqueue_job(job)

            metrics.incr("retried_jobs")

            logger.info(
                {
                    "event": "job_retry",
                    "job_id": job_id,
                    "chat_id": chat_id,
                    "retries": retries,
                }
            )

            if self.bot and chat_id:
                await self.bot.send_message(
                    chat_id=chat_id,
                    text="Temporary issue, retrying...",
                )
        else:
            # Move to DLQ
            if self.queue:
                self.queue.failed.append(job) if hasattr(self.queue, "failed") else None
                self.queue.dlq.append(job) if hasattr(self.queue, "dlq") else None
            else:
                move_to_dlq(job)

            metrics.incr("failed_jobs")

            logger.info(
                {
                    "event": "job_failed_exhausted_retries",
                    "job_id": job_id,
                    "chat_id": chat_id,
                    "error": error_msg,
                }
            )

            if self.bot and chat_id:
                await self.bot.send_message(
                    chat_id=chat_id,
                    text=f"Processing failed: {error_msg}",
                )

    async def _deliver_voice(
        self, job: dict[str, Any], chat_id: int, result_path: str
    ) -> None:
        """Deliver voice file to Telegram (idempotent)."""
        job_id = job.get("id", "unknown")

        # Check idempotency: don't send twice
        if job.get("delivered"):
            logger.info(
                {
                    "event": "delivery_skipped_already_delivered",
                    "job_id": job_id,
                    "chat_id": chat_id,
                }
            )
            return

        delivery_start = time.time()

        try:
            with open(result_path, "rb") as audio_file:
                await self.bot.send_voice(chat_id=chat_id, voice=audio_file)

            delivery_duration = time.time() - delivery_start
            metrics.observe_delivery_time(delivery_duration)

            # Mark as delivered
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
        except Exception as exc:
            logger.error(
                {
                    "event": "delivery_failed",
                    "job_id": job_id,
                    "chat_id": chat_id,
                    "error": str(exc),
                }
            )
            # Don't fail the job again, but log the delivery failure

    def _cleanup_file(self, file_path: str) -> None:
        """Remove input audio file after processing."""
        try:
            path = Path(file_path)
            if path.exists():
                path.unlink()
                logger.info(
                    {
                        "event": "file_cleanup",
                        "path": file_path,
                    }
                )
        except Exception as exc:
            logger.warning(
                {
                    "event": "file_cleanup_failed",
                    "path": file_path,
                    "error": str(exc),
                }
            )

    async def run_batch(
        self, limit: int = 10
    ) -> list[Optional[dict[str, Any]]]:
        """Process a batch of jobs."""
        results = []
        for _ in range(limit):
            result = await self.run_once()
            if result is None:
                break
            results.append(result)
        return results


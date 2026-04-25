import asyncio
import contextlib
import os

from telegram.ext import Application
from telegram.ext import CallbackContext

from .config import TOKEN
from .dispatcher import register_handlers
from .state import get_job, pop_job
from config.settings import settings
from services.logger import get_logger
from services.metrics import metrics
from services.queue import recover_stuck_jobs
from services.worker import Worker
from utils.logger import log_error, log_event


logger = get_logger(__name__)


async def _edit_status_message(context: CallbackContext, chat_id: int, message_id: int, text: str) -> None:
    try:
        await context.bot.edit_message_text(chat_id=chat_id, message_id=message_id, text=text)
    except Exception as exc:
        log_error("status_message_edit_failed", exc, chat_id=chat_id, message_id=message_id)


def _cleanup_job_files(job: dict) -> None:
    for key in ("audio", "result"):
        path = job.get(key)
        if not path:
            continue
        try:
            if os.path.exists(path):
                os.remove(path)
                log_event("file_cleaned", path=path, job_id=job.get("id"))
        except Exception as exc:
            log_error("file_cleanup_failed", exc, path=path, job_id=job.get("id"))


async def _sync_job_feedback(context: CallbackContext, job: dict) -> None:
    job_id = str(job.get("id") or "")
    if not job_id:
        return

    pending = get_job(job_id)
    if not pending:
        _cleanup_job_files(job)
        return

    chat_id = int(pending["chat_id"])
    message_id = int(pending["message_id"])

    if job.get("status") == "queued":
        await _edit_status_message(context, chat_id, message_id, "🔁 Retrying...")
        log_event("job_retrying", job_id=job_id, chat_id=chat_id)
        return

    pending = pop_job(job_id) or pending
    progress_task = pending.get("progress_task")
    if progress_task:
        progress_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await progress_task

    if job.get("status") == "done":
        if job.get("translated_text") and not job.get("result"):
            await _edit_status_message(context, chat_id, message_id, "✅ Done! English text sent.")
        else:
            await _edit_status_message(context, chat_id, message_id, "✅ Done! Check your transcript and voice reply.")
        log_event("job_completed", job_id=job_id, chat_id=chat_id, status="success")
    else:
        await _edit_status_message(context, chat_id, message_id, "⚠️ Something went wrong. Try again.")
        log_event("job_completed", job_id=job_id, chat_id=chat_id, status="failed")

    _cleanup_job_files(job)


async def run_worker_tick(context: CallbackContext) -> None:
    """
    Worker tick that processes one job per invocation.
    Integrates with metrics and stuck job recovery.
    """
    # Periodically recover stuck jobs
    try:
        if settings.stuck_job_recovery_enabled:
            stuck_jobs = recover_stuck_jobs(settings.stuck_job_timeout_sec)
            if stuck_jobs:
                logger.info(
                    {
                        "event": "stuck_jobs_recovered",
                        "count": len(stuck_jobs),
                    }
                )
                metrics.incr("stuck_jobs_recovered", len(stuck_jobs))
                log_event("stuck_jobs_recovered", count=len(stuck_jobs))

        worker = Worker(bot=context.bot)
        result = await worker.run_once()

        if result:
            await _sync_job_feedback(context, result)
            metrics.log_snapshot()
    except Exception as exc:
        log_error("run_worker_tick_failed", exc)


def start_bot() -> None:
    if not TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is not set.")

    app = Application.builder().token(TOKEN).build()
    register_handlers(app)
    if settings.enable_inline_worker:
        app.job_queue.run_repeating(run_worker_tick, interval=1.0, first=1.0)
    log_event("bot_started", inline_worker=settings.enable_inline_worker, queue_backend=settings.queue_backend)
    app.run_polling()



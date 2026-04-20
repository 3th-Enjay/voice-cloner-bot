import asyncio

from telegram.ext import Application
from telegram.ext import CallbackContext

from .config import TOKEN
from .dispatcher import register_handlers
from config.settings import settings
from services.queue import (
    dequeue_job,
    enqueue_job,
    mark_done,
    mark_failed,
    mark_running,
    should_retry,
)
from services.pipeline_runtime import process_job
from services.logger import get_logger


logger = get_logger(__name__)


async def run_worker_tick(context: CallbackContext) -> None:
    job = dequeue_job()
    if not job:
        return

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
            await context.bot.send_voice(chat_id=chat_id, voice=audio_file)
        logger.info("Job %s completed", job.get("job_id"))
    except asyncio.TimeoutError:
        job = mark_failed(job, f"Timed out after {settings.worker_timeout_sec}s")
        if should_retry(job):
            job["status"] = "queued"
            enqueue_job(job)
            await context.bot.send_message(chat_id=chat_id, text="Still processing, retrying...")
            return
        await context.bot.send_message(chat_id=chat_id, text=job["error"])
    except Exception as exc:  # noqa: BLE001
        job = mark_failed(job, str(exc))
        if should_retry(job):
            job["status"] = "queued"
            enqueue_job(job)
            await context.bot.send_message(chat_id=chat_id, text="Temporary issue, retrying...")
            return
        logger.exception("Worker job failed: %s", exc)
        await context.bot.send_message(chat_id=chat_id, text=f"Processing failed: {job['error']}")


def start_bot() -> None:
    if not TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is not set.")

    app = Application.builder().token(TOKEN).build()
    register_handlers(app)
    if settings.enable_inline_worker:
        app.job_queue.run_repeating(run_worker_tick, interval=1.0, first=1.0)
    app.run_polling()


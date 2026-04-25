import asyncio
import os
from pathlib import Path

from telegram import Update
from telegram.ext import ContextTypes

from config.languages import LANGS
from config.settings import settings
from services.queue import enqueue_job, prepare_job
from services.pipeline_runtime import synthesize_text
from utils.logger import log_error, log_event

from .keyboards import language_selection_keyboard
from .state import get_job, get_user_lang, remember_job, set_progress_task, set_user_lang


async def _edit_progress(message, text: str) -> None:
    try:
        await message.edit_text(text)
    except Exception:
        return


async def _animate_voice_progress(message, job_id: str, target_lang: str) -> None:
    steps = ["🧠 Transcribing..."]
    if target_lang != "en":
        steps.append("🌍 Translating...")
        steps.append("🔊 Generating voice...")

    index = 0
    while get_job(job_id):
        await asyncio.sleep(2.0)
        if not get_job(job_id):
            return
        await _edit_progress(message, steps[index % len(steps)])
        index += 1


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    await update.message.reply_text(
        "👋 Welcome to Voice AI Bot\n\n"
        "Use these main modes:\n"
        "• 🇺🇦 Ukrainian: English text or voice -> Ukrainian voice\n"
        "• 🇬🇧 English: Ukrainian voice -> English text\n\n"
        "Choose your language below 👇",
        reply_markup=language_selection_keyboard(),
    )


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    await update.message.reply_text(
        "Commands:\n"
        "/start - Start bot\n"
        "/lang - Change language\n"
        "/help - Show help\n\n"
        "Tips:\n"
        "🇺🇦 Ukrainian = English text or voice -> Ukrainian voice\n"
        "🇬🇧 English = Ukrainian voice -> English text"
    )


async def cmd_lang(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_user:
        return
    try:
        if context.args:
            code = context.args[0].lower().strip()
            if code not in LANGS:
                await update.message.reply_text("⚠️ Choose a valid language.")
                return
            set_user_lang(update.effective_user.id, code)
            await update.message.reply_text(
                (
                    "✅ Language set to Ukrainian.\nSend English text or voice."
                    if code == "uk"
                    else "✅ Language set to English.\nSend a Ukrainian voice note."
                    if code == "en"
                    else f"✅ Language set to {LANGS[code]}."
                )
            )
            return

        await update.message.reply_text(
            "Choose your language 👇",
            reply_markup=language_selection_keyboard(),
        )
    except Exception as exc:
        log_error("cmd_lang_failed", exc, user_id=update.effective_user.id)
        await update.message.reply_text("⚠️ Something went wrong. Try again.")


async def callback_set_lang(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not query or not query.data or not query.message or not update.effective_user:
        return
    try:
        await query.answer()
        if not query.data.startswith("set_lang:"):
            return
        code = query.data.split(":", 1)[1].strip().lower()
        if code not in LANGS:
            await query.edit_message_text("⚠️ Invalid language.")
            return
        set_user_lang(update.effective_user.id, code)
        await query.edit_message_text(
            (
                "✅ Language set to Ukrainian.\nSend English text or voice."
                if code == "uk"
                else "✅ Language set to English.\nSend a Ukrainian voice note."
                if code == "en"
                else f"✅ Language set to {LANGS[code]}.\nSend a voice note 🎤"
            )
        )
        log_event("language_selected", user_id=update.effective_user.id, language=code)
    except Exception as exc:
        log_error("callback_set_lang_failed", exc, user_id=update.effective_user.id)
        await query.message.reply_text("⚠️ Something went wrong. Try again.")


async def handle_voice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat or not update.effective_user:
        return
    if not update.message.voice:
        return
    progress_message = None

    try:
        chat_id = update.effective_chat.id
        user_id = update.effective_user.id
        target_lang = get_user_lang(user_id)
        progress_message = await update.message.reply_text("🎧 Processing your voice...")

        voice = update.message.voice
        tg_file = await voice.get_file()

        Path(settings.input_dir).mkdir(parents=True, exist_ok=True)
        input_path = Path(settings.input_dir) / f"{tg_file.file_id}.ogg"
        await tg_file.download_to_drive(str(input_path))

        job = prepare_job(
            {
                "chat_id": chat_id,
                "user_id": user_id,
                "audio": str(input_path),
                "lang": target_lang,
                "max_retries": settings.worker_max_retries,
                "status_message_id": progress_message.message_id,
            }
        )
        enqueue_job(job)

        remember_job(
            job["id"],
            {
                "chat_id": chat_id,
                "message_id": progress_message.message_id,
                "user_id": user_id,
                "lang": target_lang,
            },
        )
        progress_task = asyncio.create_task(
            _animate_voice_progress(progress_message, job["id"], target_lang)
        )
        set_progress_task(job["id"], progress_task)
        log_event(
            "voice_job_queued",
            job_id=job["id"],
            user_id=user_id,
            chat_id=chat_id,
            language=target_lang,
        )
    except Exception as exc:
        log_error("handle_voice_failed", exc, user_id=getattr(update.effective_user, "id", None))
        if progress_message:
            await _edit_progress(progress_message, "⚠️ Something went wrong. Try again.")
        else:
            await update.message.reply_text("⚠️ Something went wrong. Try again.")


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.text or not update.effective_chat or not update.effective_user:
        return
    if not update.message.text:
        return
    output_path = ""
    progress_message = None

    try:
        user_id = update.effective_user.id
        target_lang = get_user_lang(user_id)
        text = update.message.text.strip()
        if not text:
            await update.message.reply_text("⚠️ Send some text first.")
            return
        if target_lang == "en":
            await update.message.reply_text("⚠️ English mode is for voice-to-text. Choose Ukrainian, Spanish, or German.")
            return

        progress_message = await update.message.reply_text("🎧 Processing your text...")
        await _edit_progress(progress_message, "🌍 Translating...")

        loop = asyncio.get_running_loop()
        output_path = await loop.run_in_executor(
            None,
            lambda: synthesize_text(text, target_lang),
        )

        await _edit_progress(progress_message, "🔊 Generating voice...")
        await _edit_progress(progress_message, "✅ Done! Sending result...")
        await update.message.reply_text(f"📝 Ready in {LANGS.get(target_lang, target_lang)}.")
        with open(output_path, "rb") as audio_file:
            await update.message.reply_voice(voice=audio_file)

        log_event("text_tts_completed", user_id=user_id, language=target_lang, status="success")
    except Exception as exc:
        log_error("handle_text_failed", exc, user_id=getattr(update.effective_user, "id", None))
        if progress_message:
            await _edit_progress(progress_message, "⚠️ Something went wrong. Try again.")
        else:
            await update.message.reply_text("⚠️ Something went wrong. Try again.")
    finally:
        if output_path and os.path.exists(output_path):
            os.remove(output_path)
            log_event("file_cleaned", path=output_path)

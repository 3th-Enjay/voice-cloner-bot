from pathlib import Path

from telegram import Update
from telegram.ext import ContextTypes

from config.languages import LANGS
from config.settings import settings
from services.queue import enqueue_job, prepare_job

from .keyboards import language_selection_keyboard
from .lang_prefs import get_chat_target_lang, set_chat_target_lang


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    text = (
        "Send a **voice message** and I will transcribe it (Whisper), translate it, "
        "and reply with speech (Piper).\n\n"
        "Use /lang to choose output: Ukrainian, Spanish, or German.\n"
        "Use /help for details."
    )
    await update.message.reply_text(text, parse_mode="Markdown")


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message:
        return
    lines = [
        "*Commands*",
        "/start — introduction",
        "/lang — choose translation language (or `/lang es` / `uk` / `de`)",
        "/help — this message",
        "",
        "*Flow*",
        "Voice → 16 kHz WAV → Whisper → Argos → Piper → reply audio",
        "",
        f"*Default language:* `{settings.default_target_lang}`",
    ]
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


async def cmd_lang(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_chat:
        return
    chat_id = update.effective_chat.id
    if context.args:
        code = context.args[0].lower().strip()
        if code not in LANGS:
            await update.message.reply_text(
                f"Unknown code `{code}`. Use: {', '.join(sorted(LANGS))}"
            )
            return
        try:
            set_chat_target_lang(context, chat_id, code)
        except ValueError:
            await update.message.reply_text("Invalid language.")
            return
        await update.message.reply_text(
            f"Target language: **{LANGS[code]}** (`{code}`).",
            parse_mode="Markdown",
        )
        return
    await update.message.reply_text(
        "Choose output language:",
        reply_markup=language_selection_keyboard(),
    )


async def callback_set_lang(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not query or not query.data or not query.message:
        return
    await query.answer()
    if not query.data.startswith("set_lang:"):
        return
    code = query.data.split(":", 1)[1].strip().lower()
    if code not in LANGS:
        await query.edit_message_text("Invalid selection.")
        return
    chat_id = query.message.chat_id
    try:
        set_chat_target_lang(context, chat_id, code)
    except ValueError:
        await query.edit_message_text("Invalid language.")
        return
    await query.edit_message_text(
        f"Target language: {LANGS[code]} ({code}). Send a voice message when ready."
    )


async def handle_voice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.voice or not update.effective_chat:
        return

    chat_id = update.effective_chat.id
    target_lang = get_chat_target_lang(context, chat_id)

    voice = update.message.voice
    tg_file = await voice.get_file()

    Path(settings.input_dir).mkdir(parents=True, exist_ok=True)
    input_path = Path(settings.input_dir) / f"{tg_file.file_id}.ogg"
    await tg_file.download_to_drive(str(input_path))

    enqueue_job(
        prepare_job(
            {
                "chat_id": chat_id,
                "audio": str(input_path),
                "lang": target_lang,
                "max_retries": settings.worker_max_retries,
            }
        )
    )

    await update.message.reply_text(
        f"Queued ({LANGS.get(target_lang, target_lang)}). You will get the reply shortly."
    )

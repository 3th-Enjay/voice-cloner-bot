from telegram.ext import Application, CallbackQueryHandler, CommandHandler, MessageHandler, filters

from .handlers import (
    callback_set_lang,
    cmd_help,
    cmd_lang,
    cmd_start,
    handle_text,
    handle_voice,
)


def register_handlers(app: Application) -> None:
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler("lang", cmd_lang))
    app.add_handler(CallbackQueryHandler(callback_set_lang, pattern=r"^set_lang:"))
    app.add_handler(MessageHandler(filters.VOICE, handle_voice))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

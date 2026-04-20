from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from config.languages import LANGS


def language_selection_keyboard() -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(f"{LANGS[code]} ({code})", callback_data=f"set_lang:{code}")]
        for code in ("uk", "es", "de")
    ]
    return InlineKeyboardMarkup(rows)

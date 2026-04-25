from telegram import InlineKeyboardButton, InlineKeyboardMarkup


def language_selection_keyboard() -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton("🇬🇧 English", callback_data="set_lang:en")],
        [InlineKeyboardButton("🇺🇦 Ukrainian", callback_data="set_lang:uk")],
        [InlineKeyboardButton("🇪🇸 Spanish", callback_data="set_lang:es")],
        [InlineKeyboardButton("🇩🇪 German", callback_data="set_lang:de")],
    ]
    return InlineKeyboardMarkup(rows)

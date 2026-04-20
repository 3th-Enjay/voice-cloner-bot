"""Per-chat target language (in-memory; resets on bot restart)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from config.languages import LANGS
from config.settings import settings

if TYPE_CHECKING:
    from telegram.ext import ContextTypes

_BOT_DATA_KEY = "target_lang_by_chat"


def _map(context: "ContextTypes.DEFAULT_TYPE") -> dict[int, str]:
    return context.application.bot_data.setdefault(_BOT_DATA_KEY, {})


def get_chat_target_lang(context: "ContextTypes.DEFAULT_TYPE", chat_id: int) -> str:
    code = _map(context).get(chat_id)
    if code and code in LANGS:
        return code
    return settings.default_target_lang


def set_chat_target_lang(context: "ContextTypes.DEFAULT_TYPE", chat_id: int, code: str) -> None:
    c = code.lower().strip()
    if c not in LANGS:
        raise ValueError(f"unsupported language code: {code}")
    _map(context)[chat_id] = c

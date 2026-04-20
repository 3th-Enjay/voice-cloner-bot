from apps.telegram_bot.lang_prefs import get_chat_target_lang, set_chat_target_lang
from config.settings import settings


class _FakeApplication:
    def __init__(self) -> None:
        self.bot_data: dict = {}


class _FakeContext:
    def __init__(self) -> None:
        self.application = _FakeApplication()


def test_default_lang_when_empty():
    ctx = _FakeContext()
    assert get_chat_target_lang(ctx, 999) == settings.default_target_lang


def test_set_and_get_lang():
    ctx = _FakeContext()
    set_chat_target_lang(ctx, 42, "de")
    assert get_chat_target_lang(ctx, 42) == "de"

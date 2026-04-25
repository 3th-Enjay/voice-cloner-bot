import asyncio
from pathlib import Path

from apps.telegram_bot import handlers
from apps.telegram_bot.state import get_user_lang, set_user_lang, user_langs


class _FakeSentMessage:
    def __init__(self, text=""):
        self.text = text
        self.edits = []
        self.message_id = 999

    async def edit_text(self, text):
        self.edits.append(text)
        self.text = text


class _FakeReplyMessage:
    def __init__(self, text="", voice=None):
        self.text = text
        self.voice = voice
        self.replies = []
        self.voices = []

    async def reply_text(self, text, **kwargs):
        sent = _FakeSentMessage(text=text)
        self.replies.append((text, kwargs))
        return sent

    async def reply_voice(self, voice, **kwargs):
        self.voices.append((getattr(voice, "name", ""), kwargs))


class _FakeVoiceFile:
    def __init__(self, file_id="voice-file"):
        self.file_id = file_id
        self.downloads = []

    async def download_to_drive(self, path):
        Path(path).write_bytes(b"voice")
        self.downloads.append(path)


class _FakeVoice:
    def __init__(self, file_id="voice-file"):
        self.file_id = file_id

    async def get_file(self):
        return _FakeVoiceFile(file_id=self.file_id)


class _FakeCallbackMessage:
    def __init__(self, chat_id=1):
        self.chat_id = chat_id
        self.replies = []

    async def reply_text(self, text, **kwargs):
        self.replies.append((text, kwargs))
        return _FakeSentMessage(text=text)


class _FakeCallbackQuery:
    def __init__(self, data, chat_id=1):
        self.data = data
        self.message = _FakeCallbackMessage(chat_id=chat_id)
        self.answers = 0
        self.edits = []

    async def answer(self):
        self.answers += 1

    async def edit_message_text(self, text):
        self.edits.append(text)


class _FakeUser:
    def __init__(self, user_id):
        self.id = user_id


class _FakeChat:
    def __init__(self, chat_id):
        self.id = chat_id


class _FakeUpdate:
    def __init__(self, message=None, user_id=1, chat_id=1, callback_query=None):
        self.message = message
        self.effective_user = _FakeUser(user_id) if user_id is not None else None
        self.effective_chat = _FakeChat(chat_id) if chat_id is not None else None
        self.callback_query = callback_query


class _FakeContext:
    def __init__(self, args=None):
        self.args = args or []


def test_handle_text_with_uk_target_runs_tts(monkeypatch, tmp_path):
    user_langs.clear()
    set_user_lang(7, "uk")
    output_file = tmp_path / "tts.ogg"
    output_file.write_bytes(b"audio")

    monkeypatch.setattr(handlers, "synthesize_text", lambda text, target_lang: str(output_file))

    message = _FakeReplyMessage(text="Hello client")
    update = _FakeUpdate(message=message, user_id=7, chat_id=3)
    context = _FakeContext()

    asyncio.run(handlers.handle_text(update, context))

    assert message.voices
    assert any("Processing your text" in reply[0] for reply in message.replies)
    assert not output_file.exists()


def test_handle_text_with_en_target_returns_warning(monkeypatch):
    user_langs.clear()
    set_user_lang(8, "en")
    called = {"tts": False}

    def _unexpected_tts(text, target_lang):
        called["tts"] = True
        return "unexpected"

    monkeypatch.setattr(handlers, "synthesize_text", _unexpected_tts)

    message = _FakeReplyMessage(text="Hello client")
    update = _FakeUpdate(message=message, user_id=8, chat_id=4)
    context = _FakeContext()

    asyncio.run(handlers.handle_text(update, context))

    assert called["tts"] is False
    assert message.replies == [
        ("⚠️ English mode is for voice-to-text. Choose Ukrainian, Spanish, or German.", {})
    ]


def test_cmd_lang_and_callback_share_same_user_state():
    user_langs.clear()

    message = _FakeReplyMessage()
    update = _FakeUpdate(message=message, user_id=11, chat_id=5)
    context = _FakeContext(args=["uk"])

    asyncio.run(handlers.cmd_lang(update, context))
    assert get_user_lang(11) == "uk"

    query = _FakeCallbackQuery("set_lang:en", chat_id=5)
    callback_update = _FakeUpdate(message=None, user_id=11, chat_id=5, callback_query=query)

    asyncio.run(handlers.callback_set_lang(callback_update, _FakeContext()))

    assert get_user_lang(11) == "en"
    assert query.edits == ["✅ Language set to English.\nSend a Ukrainian voice note."]

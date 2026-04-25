import asyncio

from services.queue import prepare_job
from services.worker import Worker


class _FakeQueue:
    def __init__(self, jobs=None):
        self.jobs = list(jobs or [])
        self.acked = []
        self.requeued = []
        self.failed = []
        self.updated = []
        self.dlq = []

    def push(self, item):
        self.jobs.append(item)

    def pop(self):
        if not self.jobs:
            return None
        return self.jobs.pop(0)

    def update(self, job):
        self.updated.append(job)

    def requeue(self, job):
        self.requeued.append(job)


class _FakeBot:
    def __init__(self):
        self.messages = []
        self.voices = []

    async def send_message(self, chat_id, text):
        self.messages.append((chat_id, text))

    async def send_voice(self, chat_id, voice):
        self.voices.append((chat_id, getattr(voice, "name", "voice")))


def test_worker_sends_english_text_only_for_en_voice_jobs(tmp_path):
    input_file = tmp_path / "input.ogg"
    input_file.write_text("input", encoding="utf-8")
    job = prepare_job({"chat_id": 1, "audio": str(input_file), "lang": "en"})
    queue = _FakeQueue([job])
    bot = _FakeBot()

    worker = Worker(
        queue,
        bot=bot,
        process_fn=lambda job: {
            "audio_path": "",
            "transcript": "privit",
            "translated_text": "hello there",
        },
    )
    result = asyncio.run(worker.run_once())

    assert result["status"] == "done"
    assert bot.messages == [(1, "English text: hello there")]
    assert bot.voices == []

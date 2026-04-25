import asyncio
from pathlib import Path

from services.metrics import metrics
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

    def pop_blocking(self, timeout_sec):
        return self.pop()

    def update(self, job):
        self.updated.append(job)

    def recover_stuck_jobs(self, timeout_sec):
        return []

    def move_to_dlq(self, job):
        self.dlq.append(job)

    def requeue(self, job):
        self.requeued.append(job)

    def get_job(self, job_id):
        for job in self.jobs + self.acked + self.requeued + self.failed + self.updated + self.dlq:
            if job.get("id") == job_id:
                return job
        return None


class _FakeBot:
    def __init__(self):
        self.messages = []
        self.voices = []

    async def send_message(self, chat_id, text):
        self.messages.append((chat_id, text))

    async def send_voice(self, chat_id, voice):
        self.voices.append((chat_id, getattr(voice, "name", "voice")))


def test_worker_retry_requeues_failed_job(tmp_path):
    """Test that worker retries failed job on first failure."""
    input_file = tmp_path / "input.ogg"
    input_file.write_text("input", encoding="utf-8")
    job = prepare_job({"chat_id": 1, "audio": str(input_file), "lang": "es", "max_retries": 2})
    queue = _FakeQueue([job])
    bot = _FakeBot()
    worker = Worker(queue, bot=bot, process_fn=lambda job: (_ for _ in ()).throw(RuntimeError("boom")))

    result = asyncio.run(worker.run_once())

    assert result["status"] == "queued", f"Expected status='queued', got {result['status']}"
    assert result["retries"] == 1, f"Expected retries=1, got {result['retries']}"
    assert len(queue.requeued) > 0, "Expected job to be requeued"
    assert len(queue.dlq) == 0, "Expected job NOT to be in DLQ yet"
    assert bot.messages == [(1, "Temporary issue, retrying...")], f"Got messages: {bot.messages}"
    assert input_file.exists(), "Input file should not be cleaned up yet"


def test_worker_marks_failed_after_retry_limit_and_cleans_input(tmp_path):
    """Test that worker moves job to DLQ after retries exhausted and cleans input."""
    input_file = tmp_path / "input.ogg"
    input_file.write_text("input", encoding="utf-8")
    job = prepare_job(
        {
            "chat_id": 1,
            "audio": str(input_file),
            "lang": "es",
            "max_retries": 1,
            "retries": 1,  # Already retried once
        }
    )
    queue = _FakeQueue([job])
    bot = _FakeBot()
    worker = Worker(queue, bot=bot, process_fn=lambda job: (_ for _ in ()).throw(RuntimeError("final failure")))

    result = asyncio.run(worker.run_once())

    assert result["status"] == "failed", f"Expected status='failed', got {result['status']}"
    assert len(queue.failed) > 0 or len(queue.dlq) > 0, "Expected job in failed or DLQ"
    assert len(queue.dlq) > 0, "Expected job to be in DLQ"
    assert not input_file.exists(), "Input file should be cleaned up"
    assert len(bot.messages) > 0, "Expected error message to bot"
    assert "Processing failed" in bot.messages[0][1], f"Got message: {bot.messages[0][1]}"


def test_worker_tracks_metrics(tmp_path):
    """Test that worker properly tracks metrics."""
    input_file = tmp_path / "input.ogg"
    input_file.write_text("input", encoding="utf-8")
    
    # Reset metrics
    metrics._data = {
        "total_jobs": 0,
        "successful_jobs": 0,
        "failed_jobs": 0,
        "retried_jobs": 0,
        "stuck_jobs_recovered": 0,
        "avg_processing_time": 0.0,
        "avg_delivery_time": 0.0,
        "avg_queue_wait_time": 0.0,
        "processing_samples": 0,
        "delivery_samples": 0,
        "queue_wait_samples": 0,
    }
    
    job = prepare_job({"chat_id": 1, "audio": str(input_file), "lang": "es", "max_retries": 0})
    queue = _FakeQueue([job])
    bot = _FakeBot()
    
    # Successful process
    def mock_process(j):
        return str(tmp_path / "output.ogg")
    
    worker = Worker(queue, bot=bot, process_fn=mock_process)
    result = asyncio.run(worker.run_once())

    assert metrics._data["total_jobs"] == 1
    assert metrics._data["successful_jobs"] == 1
    assert metrics._data["failed_jobs"] == 0


def test_worker_no_duplicate_delivery(tmp_path):
    """Test that worker doesn't send duplicate voice messages."""
    output_file = tmp_path / "output.ogg"
    output_file.write_text("output", encoding="utf-8")
    input_file = tmp_path / "input.ogg"
    input_file.write_text("input", encoding="utf-8")
    
    job = prepare_job(
        {
            "chat_id": 1,
            "audio": str(input_file),
            "lang": "es",
            "result": str(output_file),
            "delivered": True,  # Already marked as delivered
        }
    )
    queue = _FakeQueue()
    bot = _FakeBot()
    
    # Mock a "resume" scenario where job is already marked delivered
    worker = Worker(queue, bot=bot)
    # Simulate delivery call
    asyncio.run(worker._deliver_voice(job, 1, str(output_file)))

    # Voice should NOT be sent again
    assert len(bot.voices) == 0, f"Expected no voices sent, got {len(bot.voices)}"



def test_worker_success_acks_and_cleans_files(tmp_path):
    input_file = tmp_path / "input.ogg"
    output_file = tmp_path / "result.ogg"
    temp_file = tmp_path / "temp.wav"
    input_file.write_text("input", encoding="utf-8")
    output_file.write_text("output", encoding="utf-8")
    temp_file.write_text("temp", encoding="utf-8")

    job = prepare_job({"chat_id": 1, "audio": str(input_file), "lang": "es"})
    queue = _FakeQueue([job])
    bot = _FakeBot()

    from config.settings import settings

    original_temp = settings.temp_dir
    original_send_transcription = settings.send_transcription_text
    settings.temp_dir = str(tmp_path)
    settings.send_transcription_text = True
    try:
        worker = Worker(
            queue,
            bot=bot,
            process_fn=lambda job: {"audio_path": str(output_file), "transcript": "hello there"},
        )
        result = asyncio.run(worker.run_once())
    finally:
        settings.temp_dir = original_temp
        settings.send_transcription_text = original_send_transcription

    assert result["status"] == "done"
    assert queue.acked
    assert bot.messages == [(1, "Transcript: hello there")]
    assert bot.voices
    assert not input_file.exists()
    assert not output_file.exists()
    assert not temp_file.exists()
    assert queue.updated[-1]["delivered"] is True
    assert queue.updated[-1]["delivery_duration_sec"] is not None


def test_worker_skips_duplicate_delivery_when_already_delivered(tmp_path):
    input_file = tmp_path / "input.ogg"
    output_file = tmp_path / "result.ogg"
    input_file.write_text("input", encoding="utf-8")
    output_file.write_text("output", encoding="utf-8")
    job = prepare_job({"chat_id": 1, "audio": str(input_file), "lang": "es", "delivered": True})
    queue = _FakeQueue([job])
    bot = _FakeBot()

    worker = Worker(queue, bot=bot, process_fn=lambda job: str(output_file))
    result = asyncio.run(worker.run_once())

    assert result["delivered"] is True
    assert bot.voices == []


def test_worker_delivers_transcript_for_voice_jobs(tmp_path):
    input_file = tmp_path / "input.ogg"
    output_file = tmp_path / "result.ogg"
    input_file.write_text("input", encoding="utf-8")
    output_file.write_text("output", encoding="utf-8")
    job = prepare_job({"chat_id": 1, "audio": str(input_file), "lang": "uk"})
    queue = _FakeQueue([job])
    bot = _FakeBot()

    from config.settings import settings

    original_send_transcription = settings.send_transcription_text
    settings.send_transcription_text = True
    try:
        worker = Worker(
            queue,
            bot=bot,
            process_fn=lambda job: {"audio_path": str(output_file), "transcript": "forwarded audio text"},
        )
        result = asyncio.run(worker.run_once())
    finally:
        settings.send_transcription_text = original_send_transcription

    assert result["status"] == "done"
    assert bot.messages == [(1, "Transcript: forwarded audio text")]
    assert len(bot.voices) == 1

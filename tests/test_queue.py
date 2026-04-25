from services.queue import (
    mark_done,
    mark_failed,
    mark_processing,
    mark_delivered,
    prepare_job,
    should_retry,
)


def test_prepare_job_sets_defaults():
    job = prepare_job({"audio": "a.ogg"})
    assert job["status"] == "queued"
    assert job["retries"] == 0
    assert "id" in job
    assert "created_at" in job
    assert "started_at" in job


def test_mark_processing_updates_state():
    job = prepare_job({"audio": "a.ogg"})
    processing = mark_processing(job)
    assert processing["status"] == "processing"
    assert processing["started_at"] is not None


def test_retry_logic_respects_limit():
    job = prepare_job({"audio": "a.ogg", "max_retries": 2})
    assert should_retry(job)
    failed = mark_failed(job, "oops")
    failed["retries"] = 2
    assert not should_retry(failed)


def test_mark_done_adds_result():
    job = prepare_job({"audio": "a.ogg"})
    done = mark_done(job, "out.ogg")
    assert done["status"] == "done"
    assert done["result"] == "out.ogg"


def test_mark_delivered_sets_flag():
    job = prepare_job({"audio": "a.ogg"})
    delivered = mark_delivered(job, 1.5)
    assert delivered["delivered"] is True
    assert delivered["delivery_duration_sec"] == 1.5


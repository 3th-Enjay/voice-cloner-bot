from services.queue import (
    mark_done,
    mark_failed,
    mark_running,
    prepare_job,
    should_retry,
)


def test_prepare_job_sets_defaults():
    job = prepare_job({"audio": "a.ogg"})
    assert job["status"] == "queued"
    assert job["attempts"] == 0
    assert "job_id" in job


def test_mark_running_increments_attempts():
    job = prepare_job({"audio": "a.ogg", "attempts": 0})
    running = mark_running(job)
    assert running["status"] == "running"
    assert running["attempts"] == 1


def test_retry_logic_respects_limit():
    job = prepare_job({"audio": "a.ogg", "attempts": 2, "max_retries": 2})
    assert should_retry(job)
    failed = mark_failed(job, "oops")
    failed["attempts"] = 3
    assert not should_retry(failed)


def test_mark_done_adds_result():
    job = prepare_job({"audio": "a.ogg"})
    done = mark_done(job, "out.ogg")
    assert done["status"] == "done"
    assert done["result_audio"] == "out.ogg"

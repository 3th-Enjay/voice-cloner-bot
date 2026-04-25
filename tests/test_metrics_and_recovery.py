"""
Tests for Phase 4 metrics tracking and stuck job recovery.
"""
import time
from pathlib import Path

from services.job_store import JsonJobStore
from services.logger import get_logger
from services.metrics import metrics
from services.queue import prepare_job, mark_processing

logger = get_logger(__name__)


def test_metrics_tracks_successful_jobs():
    """Test that metrics counter increments on success."""
    # Reset metrics
    metrics._data["total_jobs"] = 0
    metrics._data["successful_jobs"] = 0

    metrics.incr("total_jobs")
    metrics.incr("successful_jobs")

    snap = metrics.snapshot()
    assert snap["total_jobs"] == 1
    assert snap["successful_jobs"] == 1


def test_metrics_tracks_failed_jobs():
    """Test that metrics counter increments on failure."""
    metrics._data["failed_jobs"] = 0
    metrics.incr("failed_jobs")

    snap = metrics.snapshot()
    assert snap["failed_jobs"] == 1


def test_metrics_tracks_retried_jobs():
    """Test that metrics counter increments on retry."""
    metrics._data["retried_jobs"] = 0
    metrics.incr("retried_jobs", 2)

    snap = metrics.snapshot()
    assert snap["retried_jobs"] == 2


def test_metrics_tracks_stuck_job_recovery():
    """Test that metrics counter increments on stuck job recovery."""
    metrics._data["stuck_jobs_recovered"] = 0
    metrics.incr("stuck_jobs_recovered")

    snap = metrics.snapshot()
    assert snap["stuck_jobs_recovered"] == 1


def test_metrics_observes_processing_time():
    """Test that metrics correctly calculates average processing time."""
    metrics._data["avg_processing_time"] = 0.0
    metrics._data["processing_samples"] = 0

    metrics.observe_processing_time(10.0)
    metrics.observe_processing_time(20.0)

    snap = metrics.snapshot()
    # Average of 10.0 and 20.0 should be 15.0
    assert snap["avg_processing_time"] == 15.0
    assert snap["processing_samples"] == 2


def test_metrics_observes_delivery_time():
    """Test that metrics correctly calculates average delivery time."""
    metrics._data["avg_delivery_time"] = 0.0
    metrics._data["delivery_samples"] = 0

    metrics.observe_delivery_time(0.5)
    metrics.observe_delivery_time(1.5)

    snap = metrics.snapshot()
    # Average of 0.5 and 1.5 should be 1.0
    assert snap["avg_delivery_time"] == 1.0
    assert snap["delivery_samples"] == 2


def test_metrics_observes_queue_wait_time():
    """Test that metrics correctly calculates average queue wait time."""
    metrics._data["avg_queue_wait_time"] = 0.0
    metrics._data["queue_wait_samples"] = 0

    metrics.observe_queue_wait_time(2.0)
    metrics.observe_queue_wait_time(4.0)

    snap = metrics.snapshot()
    # Average of 2.0 and 4.0 should be 3.0
    assert snap["avg_queue_wait_time"] == 3.0
    assert snap["queue_wait_samples"] == 2


def test_metrics_dumps_to_json(tmp_path):
    """Test that metrics dumps to JSON file at intervals."""
    from config.settings import settings

    metrics_path = tmp_path / "metrics.json"
    original_dump_path = settings.metrics_dump_path
    original_dump_interval = settings.metrics_dump_interval_sec

    # Override settings
    settings.metrics_dump_path = str(metrics_path)
    settings.metrics_dump_interval_sec = 0  # Force dump

    try:
        metrics._data["total_jobs"] = 42
        metrics._data["successful_jobs"] = 40
        metrics.incr("failed_jobs")  # Trigger dump

        assert metrics_path.exists(), f"Metrics file not created at {metrics_path}"
        content = metrics_path.read_text(encoding="utf-8")
        assert "42" in content, "total_jobs not found in metrics file"
        assert "40" in content, "successful_jobs not found in metrics file"
    finally:
        settings.metrics_dump_path = original_dump_path
        settings.metrics_dump_interval_sec = original_dump_interval


def test_job_store_recovers_stuck_jobs(tmp_path):
    """Test that job store can detect and recover stuck jobs."""
    store = JsonJobStore(tmp_path / "jobs.json")

    # Create a job that looks stuck
    now = time.time()
    stuck_job = prepare_job(
        {
            "chat_id": 1,
            "audio": "test.ogg",
            "lang": "es",
        }
    )
    stuck_job = mark_processing(stuck_job)
    stuck_job["started_at"] = now - 400  # 400 seconds ago

    # Push to queue and mark as processing
    store.push(stuck_job)
    store.pop()  # Marks it as processing

    # Now recover stuck jobs (timeout = 300 seconds)
    recovered = store.recover_stuck_jobs(300)

    assert len(recovered) == 1, f"Expected 1 recovered job, got {len(recovered)}"
    assert recovered[0]["id"] == stuck_job["id"]

    # Verify it's back in the queue
    queued = store.pop()
    assert queued is not None
    assert queued["id"] == stuck_job["id"]


def test_job_store_ignores_recent_jobs(tmp_path):
    """Test that job store doesn't recover jobs that are recent."""
    store = JsonJobStore(tmp_path / "jobs.json")

    now = time.time()
    recent_job = prepare_job(
        {
            "chat_id": 1,
            "audio": "test.ogg",
            "lang": "es",
        }
    )
    recent_job = mark_processing(recent_job)
    recent_job["started_at"] = now - 10  # Only 10 seconds ago

    store.push(recent_job)
    store.pop()  # Marks it as processing

    # Try to recover with 300 second timeout
    recovered = store.recover_stuck_jobs(300)

    assert len(recovered) == 0, f"Expected 0 recovered jobs, got {len(recovered)}"


def test_job_store_move_to_dlq(tmp_path):
    """Test that failed jobs can be moved to DLQ."""
    store = JsonJobStore(tmp_path / "jobs.json")

    job = prepare_job(
        {
            "chat_id": 1,
            "audio": "test.ogg",
            "lang": "es",
        }
    )
    job["status"] = "failed"
    job["error"] = "Test error"

    store.move_to_dlq(job)

    # Check DLQ file exists
    dlq_path = tmp_path / "jobs_dlq.json"
    assert dlq_path.exists(), "DLQ file not created"

    dlq_content = dlq_path.read_text(encoding="utf-8")
    assert job["id"] in dlq_content, "Job not found in DLQ"


def test_canonical_job_schema_compliance(tmp_path):
    """Test that prepare_job creates valid canonical schema."""
    job = prepare_job(
        {
            "chat_id": 1,
            "audio": "test.ogg",
            "lang": "es",
        }
    )

    # Check all canonical fields exist
    assert "id" in job
    assert job["status"] == "queued"
    assert "created_at" in job
    assert "updated_at" in job
    assert "started_at" in job
    assert job["started_at"] is None
    assert "finished_at" in job
    assert job["finished_at"] is None
    assert "delivered" in job
    assert job["delivered"] is False
    assert "retries" in job
    assert job["retries"] == 0
    assert "error" not in job
    assert "result" not in job

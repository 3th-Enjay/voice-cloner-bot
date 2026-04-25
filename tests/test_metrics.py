from config.settings import settings
from services.metrics import MetricsStore


def test_metrics_tracks_rolling_averages():
    store = MetricsStore()
    store.incr("total_jobs")
    store.incr("successful_jobs")
    store.observe_queue_wait_time(2.0)
    store.observe_processing_time(4.0)
    store.observe_delivery_time(1.0)
    store.observe_processing_time(6.0)

    snap = store.snapshot()
    assert snap["total_jobs"] == 1
    assert snap["successful_jobs"] == 1
    assert snap["avg_queue_wait_time"] == 2.0
    assert snap["avg_delivery_time"] == 1.0
    assert snap["avg_processing_time"] == 5.0


def test_metrics_optional_dump(tmp_path):
    store = MetricsStore()
    original_path = settings.metrics_dump_path
    original_interval = settings.metrics_dump_interval_sec
    settings.metrics_dump_path = str(tmp_path / "metrics.json")
    settings.metrics_dump_interval_sec = 0
    try:
        store.incr("total_jobs")
        assert not (tmp_path / "metrics.json").exists()
        settings.metrics_dump_interval_sec = 1
        store.incr("failed_jobs")
        assert (tmp_path / "metrics.json").exists()
    finally:
        settings.metrics_dump_path = original_path
        settings.metrics_dump_interval_sec = original_interval

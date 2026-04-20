import tempfile
from pathlib import Path

from services.job_store import JsonJobStore


def test_json_job_store_fifo_order():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "jobs.json"
        store = JsonJobStore(path)
        assert store.pop() is None
        store.push({"job_id": "a"})
        store.push({"job_id": "b"})
        assert store.pop() == {"job_id": "a"}
        assert store.pop() == {"job_id": "b"}
        assert store.pop() is None


def test_json_job_store_persists_across_instances():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "jobs.json"
        JsonJobStore(path).push({"x": 1})
        reloaded = JsonJobStore(path)
        assert reloaded.pop() == {"x": 1}


def test_json_job_store_corrupt_file_resets_queue():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "jobs.json"
        path.write_text("not json {{{", encoding="utf-8")
        store = JsonJobStore(path)
        assert store.pop() is None
        store.push({"ok": True})
        assert store.pop() == {"ok": True}

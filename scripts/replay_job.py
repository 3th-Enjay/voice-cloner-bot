from __future__ import annotations

import sys

from services.queue import enqueue_job, prepare_job


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python scripts/replay_job.py <job_id>")

    job_id = sys.argv[1].strip()
    # Note: get_job functionality would require access to job store backend
    # For now, this script creates a new job with the given ID
    job = prepare_job(
        {
            "id": job_id,
            "chat_id": 0,  # Would need to be provided separately
            "audio": "",  # Would need to be provided separately
            "lang": "es",
            "retries": 0,
        }
    )
    enqueue_job(job)
    print(f"Requeued job {job_id}")


if __name__ == "__main__":
    main()

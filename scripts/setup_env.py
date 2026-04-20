"""Create storage dirs and verify basic host dependencies."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    for rel in ("storage/input", "storage/output", "storage/temp", "models/rvc", "models/piper"):
        p = ROOT / rel
        p.mkdir(parents=True, exist_ok=True)
        print(f"ok: {p}")

    if not shutil.which("ffmpeg"):
        print("WARNING: ffmpeg not found in PATH (required for audio I/O).", file=sys.stderr)
    else:
        print("ok: ffmpeg in PATH")

    print("Setup finished.")


if __name__ == "__main__":
    main()

from __future__ import annotations

from pathlib import Path
from typing import Iterable

from config.settings import settings
from services.logger import get_logger

logger = get_logger(__name__)


def cleanup_temp_files(paths: Iterable[str] | None = None) -> None:
    if paths is None:
        candidates = Path(settings.temp_dir).glob("*")
    else:
        candidates = [Path(path) for path in paths]
    for path in candidates:
        _cleanup_path(path, label="temp")


def cleanup_input(audio_path: str) -> None:
    _cleanup_path(Path(audio_path), label="input")


def cleanup_output(result_path: str) -> None:
    _cleanup_path(Path(result_path), label="output")


def _cleanup_path(path: Path, *, label: str) -> None:
    try:
        if not path.exists():
            return
        if path.is_file():
            path.unlink()
            logger.info("Cleaned %s file: %s", label, path)
    except OSError as exc:
        logger.warning("Failed to clean %s file %s: %s", label, path, exc)

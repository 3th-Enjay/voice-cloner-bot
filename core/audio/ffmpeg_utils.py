from pathlib import Path
import shutil
from uuid import uuid4

import ffmpeg


def _target_path(output_dir: str, stem: str, suffix: str) -> str:
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    return str(Path(output_dir) / f"{stem}_{uuid4().hex[:8]}{suffix}")


def _ensure_ffmpeg_binary() -> None:
    if shutil.which("ffmpeg"):
        return
    raise RuntimeError("ffmpeg binary is not available in PATH.")


def _run_ffmpeg(stream) -> None:
    try:
        ffmpeg.run(stream, overwrite_output=True, quiet=True)
    except ffmpeg.Error as exc:
        stderr = exc.stderr.decode("utf-8", errors="ignore") if exc.stderr else ""
        raise RuntimeError(f"ffmpeg processing failed: {stderr.strip()}") from exc


def convert_to_wav(input_audio: str, output_dir: str = "storage/temp") -> str:
    """Convert input audio to a 16kHz mono WAV file."""
    _ensure_ffmpeg_binary()
    in_path = Path(input_audio)
    if not in_path.exists():
        raise RuntimeError(f"Input audio not found: {input_audio}")

    output_path = _target_path(output_dir, in_path.stem or "audio", ".wav")
    stream = ffmpeg.input(str(in_path))
    stream = ffmpeg.output(
        stream,
        output_path,
        ar=16000,
        ac=1,
        format="wav",
        acodec="pcm_s16le",
    )
    _run_ffmpeg(stream)
    return output_path


def normalize_audio(audio_path: str) -> str:
    """Normalize loudness and keep 16kHz mono WAV."""
    _ensure_ffmpeg_binary()
    in_path = Path(audio_path)
    if not in_path.exists():
        raise RuntimeError(f"Audio file not found for normalization: {audio_path}")

    output_path = _target_path("storage/temp", in_path.stem or "norm", ".wav")
    stream = ffmpeg.input(str(in_path))
    stream = ffmpeg.output(
        stream,
        output_path,
        af="dynaudnorm=f=150:g=15",
        ar=16000,
        ac=1,
        format="wav",
        acodec="pcm_s16le",
    )
    _run_ffmpeg(stream)
    return output_path


def postprocess_speech(audio_path: str, output_dir: str = "storage/temp") -> str:
    """
    Trim trailing silence and apply a gentle limiter; output 16kHz mono WAV for export step.
    """
    _ensure_ffmpeg_binary()
    in_path = Path(audio_path)
    if not in_path.exists():
        raise RuntimeError(f"Audio file not found for postprocess: {audio_path}")

    output_path = _target_path(output_dir, (in_path.stem or "speech") + "_pp", ".wav")
    af = (
        "silenceremove=stop_periods=-1:stop_duration=0.4:stop_threshold=-42dB,"
        "alimiter=limit=0.98"
    )
    stream = ffmpeg.input(str(in_path))
    stream = ffmpeg.output(
        stream,
        output_path,
        af=af,
        ar=16000,
        ac=1,
        format="wav",
        acodec="pcm_s16le",
    )
    _run_ffmpeg(stream)
    return output_path


def export_for_telegram(audio_path: str, output_dir: str = "storage/output", fmt: str = "ogg") -> str:
    """Export to Telegram-friendly output format (`ogg` or `mp3`)."""
    _ensure_ffmpeg_binary()
    in_path = Path(audio_path)
    if not in_path.exists():
        raise RuntimeError(f"Audio file not found for export: {audio_path}")

    format_name = fmt if fmt in {"ogg", "mp3"} else "ogg"
    codec = "libopus" if format_name == "ogg" else "libmp3lame"
    ext = f".{format_name}"
    output_path = _target_path(output_dir, in_path.stem or "result", ext)
    stream = ffmpeg.input(str(in_path))
    stream = ffmpeg.output(
        stream,
        output_path,
        ar=48000 if format_name == "ogg" else 44100,
        ac=1,
        acodec=codec,
        format=format_name,
    )
    _run_ffmpeg(stream)
    return output_path


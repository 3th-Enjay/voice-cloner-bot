from config.settings import settings
from core.audio.ffmpeg_utils import export_for_telegram, normalize_audio, postprocess_speech


class AudioPostprocessor:
    def normalize(self, audio_path: str) -> str:
        return normalize_audio(audio_path)

    def postprocess(self, audio_path: str) -> str:
        if not settings.enable_speech_postprocess:
            return audio_path
        return postprocess_speech(audio_path, output_dir=settings.temp_dir)

    def export(self, audio_path: str, fmt: str | None = None) -> str:
        use_fmt = fmt or settings.telegram_audio_format
        return export_for_telegram(
            audio_path,
            output_dir=settings.output_dir,
            fmt=use_fmt,
        )


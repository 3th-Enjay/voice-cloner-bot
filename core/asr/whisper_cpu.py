from core.interfaces.asr_interface import ASRInterface
from typing import Optional


class WhisperCPU(ASRInterface):
    def __init__(
        self,
        model_size: str = "small",
        compute_type: str = "int8",
        beam_size: int = 1,
        language: Optional[str] = None,
    ):
        self.model_size = model_size
        self.compute_type = compute_type
        self.beam_size = beam_size
        self.language = language
        self._model = None

    def _ensure_model(self):
        if self._model is not None:
            return self._model
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise RuntimeError(
                "faster-whisper is not installed. Install dependencies with `pip install -r requirements.txt`."
            ) from exc

        self._model = WhisperModel(self.model_size, device="cpu", compute_type=self.compute_type)
        return self._model

    @staticmethod
    def _cleanup_text(text: str) -> str:
        return " ".join(text.strip().split())

    def transcribe_detailed(self, audio_path: str) -> dict[str, str]:
        model = self._ensure_model()
        segments, info = model.transcribe(
            audio_path,
            language=self.language,
            beam_size=self.beam_size,
            vad_filter=True,
        )
        raw_text = " ".join(segment.text for segment in segments if segment.text)
        info_language = getattr(info, "language", None)
        return {
            "text": self._cleanup_text(raw_text),
            "language": str(info_language or self.language or "").strip().lower(),
        }

    def transcribe(self, audio_path: str) -> str:
        return self.transcribe_detailed(audio_path)["text"]

    def translate_to_english(self, audio_path: str, source_lang: Optional[str] = None) -> str:
        model = self._ensure_model()
        segments, _ = model.transcribe(
            audio_path,
            task="translate",
            language=source_lang or None,
            beam_size=self.beam_size,
            vad_filter=True,
        )
        raw_text = " ".join(segment.text for segment in segments if segment.text)
        return self._cleanup_text(raw_text)

    def batch_transcribe(self, files: list[str]) -> list[str]:
        return [self.transcribe(path) for path in files]


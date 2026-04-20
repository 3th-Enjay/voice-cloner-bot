import shutil
import subprocess
from pathlib import Path
from typing import Optional
from uuid import uuid4

from core.interfaces.tts_interface import TTSInterface


class PiperTTS(TTSInterface):
    def __init__(
        self,
        model_path: str,
        output_dir: str = "storage/temp",
        piper_binary: str = "piper",
        model_paths_by_lang: Optional[dict[str, str]] = None,
    ):
        self.model_path = model_path
        self.output_dir = output_dir
        self.piper_binary = piper_binary
        self._model_paths_by_lang = model_paths_by_lang or {}

    @staticmethod
    def _clean_text(text: str) -> str:
        return " ".join(text.strip().split())

    def _next_output_path(self, target_lang: str) -> str:
        Path(self.output_dir).mkdir(parents=True, exist_ok=True)
        return str(Path(self.output_dir) / f"tts_{target_lang}_{uuid4().hex[:8]}.wav")

    def _resolve_model(self, target_lang: str) -> str:
        candidate = self._model_paths_by_lang.get(target_lang)
        if candidate and Path(candidate).is_file():
            return candidate
        if Path(self.model_path).is_file():
            return self.model_path
        raise RuntimeError(
            f"No Piper model for language '{target_lang}'. "
            f"Set PIPER_MODEL_{target_lang.upper()} or PIPER_MODEL_PATH."
        )

    def synthesize(self, text: str, target_lang: str) -> str:
        if not shutil.which(self.piper_binary):
            raise RuntimeError(
                f"Piper binary '{self.piper_binary}' was not found in PATH."
            )
        model_file = self._resolve_model(target_lang)

        clean_text = self._clean_text(text)
        output_path = self._next_output_path(target_lang=target_lang)

        cmd = [
            self.piper_binary,
            "--model",
            model_file,
            "--output_file",
            output_path,
        ]

        result = subprocess.run(
            cmd,
            input=clean_text,
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"Piper synthesis failed with code {result.returncode}: {result.stderr.strip()}"
            )
        return output_path


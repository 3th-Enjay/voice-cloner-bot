from .loader import RVCModelLoader
from core.interfaces.rvc_interface import RVCInterface


class RVCInference(RVCInterface):
    """
    CPU RVC placeholder: passes audio through unchanged.

    Wire a real RVC inference engine here when you add a supported runtime
    (often GPU); keep this module inference-only (no training).
    """
    def __init__(self, model_path: str, index_path: str | None = None):
        self.loader = RVCModelLoader()
        self.model = self.loader.load_model(model_path=model_path, index_path=index_path)

    def preprocess_audio(self, audio_path: str) -> str:
        return audio_path

    def apply_voice(self, audio_path: str) -> str:
        prepared = self.preprocess_audio(audio_path)
        return self.postprocess_audio(prepared)

    def postprocess_audio(self, audio_path: str) -> str:
        return audio_path


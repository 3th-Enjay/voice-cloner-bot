from abc import ABC, abstractmethod


class ASRInterface(ABC):
    @abstractmethod
    def transcribe(self, audio_path: str) -> str:
        raise NotImplementedError

    @abstractmethod
    def batch_transcribe(self, files: list[str]) -> list[str]:
        raise NotImplementedError

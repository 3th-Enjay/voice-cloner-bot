from abc import ABC, abstractmethod


class RVCInterface(ABC):
    @abstractmethod
    def apply_voice(self, audio_path: str) -> str:
        raise NotImplementedError

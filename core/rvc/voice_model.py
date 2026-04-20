from dataclasses import dataclass


@dataclass
class VoiceModel:
    model_path: str
    index_path: str | None = None


from dataclasses import dataclass


@dataclass
class PipelineState:
    input_audio: str
    target_lang: str
    transcribed_text: str = ""
    translated_text: str = ""
    output_audio: str = ""


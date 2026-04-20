from .orchestrator import VoicePipeline


class PipelineProcessor:
    def __init__(self, pipeline: VoicePipeline):
        self.pipeline = pipeline

    def process(self, input_audio: str, target_lang: str) -> str:
        return self.pipeline.run(input_audio=input_audio, target_lang=target_lang)


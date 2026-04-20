from core.pipeline.orchestrator import VoicePipeline


class _StubAudio:
    def convert_to_wav(self, input_audio):
        return input_audio

    def normalize(self, audio):
        return audio

    def postprocess(self, audio):
        return audio

    def export(self, audio):
        return f"exported::{audio}"


class _StubASR:
    def transcribe(self, wav):
        return "hello"


class _StubTranslator:
    def translate(self, text, target_lang):
        return "hola"


class _StubTTS:
    def synthesize(self, text, target_lang):
        return "speech.wav"


class _StubRVC:
    def apply_voice(self, speech):
        return "final.wav"


def test_pipeline_run_returns_audio_path():
    pipeline = VoicePipeline(_StubASR(), _StubTranslator(), _StubTTS(), _StubRVC(), _StubAudio())
    assert pipeline.run("in.ogg", "es") == "exported::final.wav"


def test_pipeline_without_rvc_exports_tts_audio():
    pipeline = VoicePipeline(_StubASR(), _StubTranslator(), _StubTTS(), None, _StubAudio())
    assert pipeline.run("in.ogg", "es") == "exported::speech.wav"

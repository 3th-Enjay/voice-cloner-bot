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

    def translate_to_english(self, wav, source_lang=None):
        return f"english::{source_lang or 'auto'}"


class _StubTranslator:
    def translate(self, text, target_lang):
        return "hola"

    def translate_from(self, text, from_lang, target_lang):
        return f"{from_lang}->{target_lang}::{text}"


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


class _DetailedASR:
    def transcribe_detailed(self, wav):
        return {"text": "privit", "language": "uk"}

    def translate_to_english(self, wav, source_lang=None):
        return f"english::{source_lang}"


def test_pipeline_target_en_uses_asr_translation_for_non_english_source():
    pipeline = VoicePipeline(_DetailedASR(), _StubTranslator(), _StubTTS(), None, _StubAudio())

    result = pipeline.run_detailed("in.ogg", "en")

    assert result["audio_path"] == ""
    assert result["transcript"] == "privit"
    assert result["translated_text"] == "english::uk"
    assert result["source_language"] == "uk"

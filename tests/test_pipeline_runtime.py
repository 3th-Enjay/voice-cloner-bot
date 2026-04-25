from services import pipeline_runtime


class _StubTranslator:
    def translate_from(self, text, from_lang, target_lang):
        return f"{from_lang}->{target_lang}::{text}"

    def translate(self, text, target_lang):
        return f"auto->{target_lang}::{text}"


class _StubTTS:
    def __init__(self):
        self.calls = []

    def synthesize(self, text, target_lang):
        self.calls.append((text, target_lang))
        return "speech.wav"


class _StubAudio:
    def normalize(self, audio):
        return audio

    def postprocess(self, audio):
        return audio

    def export(self, audio):
        return f"exported::{audio}"


class _StubPipeline:
    def __init__(self):
        self.translator = _StubTranslator()
        self.tts = _StubTTS()
        self.audio = _StubAudio()
        self.rvc = None


def test_translate_text_uses_default_source_lang(monkeypatch):
    stub_pipeline = _StubPipeline()
    monkeypatch.setattr(pipeline_runtime, "get_pipeline", lambda: stub_pipeline)

    translated = pipeline_runtime.translate_text(" Hello there ", "uk")

    assert translated == "en->uk::Hello there"


def test_synthesize_text_translates_before_tts(monkeypatch):
    stub_pipeline = _StubPipeline()
    monkeypatch.setattr(pipeline_runtime, "get_pipeline", lambda: stub_pipeline)

    output = pipeline_runtime.synthesize_text("Hello client", "uk")

    assert output == "exported::speech.wav"
    assert stub_pipeline.tts.calls == [("en->uk::Hello client", "uk")]

from core.tts.piper_tts import PiperTTS


def test_clean_text_collapses_whitespace():
    assert PiperTTS._clean_text("  hello \n  world\t ") == "hello world"

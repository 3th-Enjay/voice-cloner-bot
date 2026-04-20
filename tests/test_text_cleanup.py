from core.text.cleanup import clean_transcription


def test_clean_transcription_collapses_whitespace():
    assert clean_transcription("  hello   \n world  ") == "hello world"


def test_clean_transcription_strips_brackets():
    assert clean_transcription("Hi [music] there") == "Hi there"


def test_clean_transcription_empty_parentheses():
    assert clean_transcription("Test () ok") == "Test ok"

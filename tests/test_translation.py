from core.translation.argos_translator import ArgosTranslator


def test_translate_uses_translation_object():
    translator = ArgosTranslator()
    translator._find_translation = lambda target_lang: type(  # type: ignore[method-assign]
        "T",
        (),
        {"translate": lambda self, text: f"{target_lang}:{text}"},
    )()
    out = translator.translate("  hello   world ", "de")
    assert out == "de:hello world"


def test_translate_empty_text_returns_empty():
    translator = ArgosTranslator()
    assert translator.translate(" \n\t ", "es") == ""


def test_translate_rejects_unknown_target_language():
    translator = ArgosTranslator()
    try:
        translator.translate("hello", "fr")
        raise AssertionError("expected RuntimeError")
    except RuntimeError as exc:
        assert "Unsupported" in str(exc)

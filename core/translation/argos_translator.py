from typing import Optional

from config.languages import LANGS
from core.interfaces.translator_interface import TranslatorInterface


class ArgosTranslator(TranslatorInterface):
    def __init__(self, from_lang: str = "en"):
        self.from_lang = from_lang
        self._translate = None
        self._installed = None

    def _ensure_backend(self):
        if self._translate is not None:
            return self._translate
        try:
            import argostranslate.translate as translate
        except ImportError as exc:
            raise RuntimeError(
                "argos-translate is not installed. Install dependencies with `pip install -r requirements.txt`."
            ) from exc
        self._translate = translate
        return self._translate

    def _ensure_pair(self, target_lang: str):
        if self._installed is not None:
            return
        translate = self._ensure_backend()
        # Cache installed languages list after first successful backend load.
        self._installed = translate.get_installed_languages()

    def _find_translation(self, target_lang: str, from_lang: Optional[str] = None):
        translate = self._ensure_backend()
        self._ensure_pair(target_lang)
        source_lang = from_lang or self.from_lang

        from_language: Optional[object] = None
        to_language: Optional[object] = None
        for lang in self._installed:
            if getattr(lang, "code", "") == source_lang:
                from_language = lang
            if getattr(lang, "code", "") == target_lang:
                to_language = lang

        if not from_language or not to_language:
            raise RuntimeError(
                f"Argos language pair not installed for {source_lang}->{target_lang}. "
                "Install required Argos packages first."
            )

        translation = from_language.get_translation(to_language)
        if translation is None:
            raise RuntimeError(
                f"Argos translation object unavailable for {source_lang}->{target_lang}."
            )
        return translation

    def translate(self, text: str, target_lang: str) -> str:
        return self.translate_from(text=text, from_lang=self.from_lang, target_lang=target_lang)

    def translate_from(self, text: str, from_lang: str, target_lang: str) -> str:
        if target_lang not in LANGS:
            raise RuntimeError(
                f"Unsupported target language '{target_lang}'. "
                f"Use one of: {', '.join(sorted(LANGS))}"
            )
        clean_text = " ".join(text.strip().split())
        if not clean_text:
            return ""
        translation = self._find_translation(target_lang=target_lang, from_lang=from_lang)
        return str(translation.translate(clean_text))


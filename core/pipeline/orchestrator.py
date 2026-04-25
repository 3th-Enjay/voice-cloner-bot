from typing import Optional

from core.interfaces.asr_interface import ASRInterface
from core.interfaces.rvc_interface import RVCInterface
from core.interfaces.translator_interface import TranslatorInterface
from core.interfaces.tts_interface import TTSInterface
from core.text.cleanup import clean_transcription


class VoicePipeline:
    def __init__(
        self,
        asr: ASRInterface,
        translator: TranslatorInterface,
        tts: TTSInterface,
        rvc: Optional[RVCInterface],
        audio,
    ):
        self.asr = asr
        self.translator = translator
        self.tts = tts
        self.rvc = rvc
        self.audio = audio

    def run_detailed(self, input_audio: str, target_lang: str) -> dict[str, str]:
        wav = self.audio.convert_to_wav(input_audio)
        wav = self.audio.normalize(wav)

        source_lang = ""
        if hasattr(self.asr, "transcribe_detailed"):
            asr_result = self.asr.transcribe_detailed(wav)
            text = asr_result.get("text", "")
            source_lang = asr_result.get("language", "")
        else:
            text = self.asr.transcribe(wav)
        text = clean_transcription(text)

        source_lang = source_lang or getattr(self.translator, "from_lang", "")
        if target_lang == "en":
            if source_lang == "en":
                translated = text
            elif hasattr(self.asr, "translate_to_english"):
                translated = self.asr.translate_to_english(wav, source_lang=source_lang or None)
            else:
                translated = (
                    self.translator.translate_from(text, source_lang, target_lang)
                    if hasattr(self.translator, "translate_from")
                    else self.translator.translate(text, target_lang)
                )
        else:
            translated = (
                self.translator.translate_from(text, source_lang, target_lang)
                if hasattr(self.translator, "translate_from")
                else self.translator.translate(text, target_lang)
            )

        if target_lang == "en":
            return {
                "transcript": text,
                "translated_text": translated,
                "audio_path": "",
                "source_language": source_lang,
            }

        speech = self.tts.synthesize(translated, target_lang)
        speech = self.audio.normalize(speech)

        if self.rvc:
            speech = self.rvc.apply_voice(speech)

        speech = self.audio.postprocess(speech)
        final_audio = self.audio.export(speech)
        return {
            "transcript": text,
            "translated_text": translated,
            "audio_path": final_audio,
            "source_language": source_lang,
        }

    def run(self, input_audio: str, target_lang: str) -> str:
        return self.run_detailed(input_audio=input_audio, target_lang=target_lang)["audio_path"]


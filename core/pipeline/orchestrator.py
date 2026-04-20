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

    def run(self, input_audio: str, target_lang: str) -> str:
        wav = self.audio.convert_to_wav(input_audio)
        wav = self.audio.normalize(wav)

        text = self.asr.transcribe(wav)
        text = clean_transcription(text)
        translated = self.translator.translate(text, target_lang)
        speech = self.tts.synthesize(translated, target_lang)
        speech = self.audio.normalize(speech)

        if self.rvc:
            speech = self.rvc.apply_voice(speech)

        speech = self.audio.postprocess(speech)
        final_audio = self.audio.export(speech)
        return final_audio


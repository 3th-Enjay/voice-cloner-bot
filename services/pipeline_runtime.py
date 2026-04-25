from config.settings import settings
from core.asr.whisper_cpu import WhisperCPU
from core.audio.processor import AudioProcessor
from core.pipeline.orchestrator import VoicePipeline
from core.rvc.inference import RVCInference
from core.translation.argos_translator import ArgosTranslator
from core.tts.piper_tts import PiperTTS
from core.text.cleanup import clean_transcription


_pipeline: VoicePipeline | None = None


def get_pipeline() -> VoicePipeline:
    global _pipeline
    if _pipeline is not None:
        return _pipeline

    asr = WhisperCPU(
        model_size=settings.whisper_model_size,
        compute_type=settings.whisper_compute_type,
    )
    translator = ArgosTranslator(from_lang=settings.source_lang)
    tts = PiperTTS(
        model_path=settings.piper_model_path,
        output_dir=settings.temp_dir,
        piper_binary=settings.piper_binary,
        model_paths_by_lang=settings.piper_models_by_lang(),
    )
    audio = AudioProcessor()
    rvc = None
    if settings.enable_rvc:
        rvc = RVCInference(
            model_path=settings.rvc_model_path,
            index_path=settings.rvc_index_path,
        )

    _pipeline = VoicePipeline(
        asr=asr,
        translator=translator,
        tts=tts,
        rvc=rvc,
        audio=audio,
    )
    return _pipeline


def process_job(job: dict) -> dict[str, str]:
    audio_path = str(job["audio"])
    target_lang = str(job.get("lang") or settings.default_target_lang)
    pipeline = get_pipeline()
    return pipeline.run_detailed(input_audio=audio_path, target_lang=target_lang)


def translate_text(text: str, target_lang: str, source_lang: str | None = None) -> str:
    pipeline = get_pipeline()
    clean_text = clean_transcription(text)
    if not clean_text:
        raise RuntimeError("Text message is empty after cleanup.")

    from_lang = (source_lang or settings.source_lang).strip().lower()
    if not from_lang or from_lang == target_lang:
        return clean_text

    if hasattr(pipeline.translator, "translate_from"):
        return pipeline.translator.translate_from(
            text=clean_text,
            from_lang=from_lang,
            target_lang=target_lang,
        )
    return pipeline.translator.translate(clean_text, target_lang)


def synthesize_text(text: str, target_lang: str) -> str:
    pipeline = get_pipeline()
    speak_text = translate_text(text, target_lang=target_lang)
    speech = pipeline.tts.synthesize(speak_text, target_lang)
    speech = pipeline.audio.normalize(speech)
    if pipeline.rvc:
        speech = pipeline.rvc.apply_voice(speech)
    speech = pipeline.audio.postprocess(speech)
    return pipeline.audio.export(speech)

from config.settings import settings
from core.asr.whisper_cpu import WhisperCPU
from core.audio.processor import AudioProcessor
from core.pipeline.orchestrator import VoicePipeline
from core.rvc.inference import RVCInference
from core.translation.argos_translator import ArgosTranslator
from core.tts.piper_tts import PiperTTS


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


def process_job(job: dict) -> str:
    audio_path = str(job["audio"])
    target_lang = str(job.get("lang") or settings.default_target_lang)
    pipeline = get_pipeline()
    return pipeline.run(input_audio=audio_path, target_lang=target_lang)

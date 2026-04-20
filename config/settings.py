from dataclasses import dataclass
import os


@dataclass
class Settings:
    telegram_bot_token: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    default_target_lang: str = os.getenv("DEFAULT_TARGET_LANG", "es")
    source_lang: str = os.getenv("SOURCE_LANG", "en")
    whisper_model_size: str = os.getenv("WHISPER_MODEL_SIZE", "small")
    whisper_compute_type: str = os.getenv("WHISPER_COMPUTE_TYPE", "int8")
    piper_binary: str = os.getenv("PIPER_BINARY", "piper")
    piper_model_path: str = os.getenv("PIPER_MODEL_PATH", "models/piper/model.onnx")
    piper_model_es: str = os.getenv("PIPER_MODEL_ES", "")
    piper_model_uk: str = os.getenv("PIPER_MODEL_UK", "")
    piper_model_de: str = os.getenv("PIPER_MODEL_DE", "")
    telegram_audio_format: str = os.getenv("TELEGRAM_AUDIO_FORMAT", "ogg")
    enable_speech_postprocess: bool = os.getenv("ENABLE_SPEECH_POSTPROCESS", "1") == "1"
    enable_rvc: bool = os.getenv("ENABLE_RVC", "0") == "1"
    rvc_model_path: str = os.getenv("RVC_MODEL_PATH", "models/rvc/my_voice.pth")
    rvc_index_path: str = os.getenv("RVC_INDEX_PATH", "models/rvc/my_voice.index")
    worker_timeout_sec: int = int(os.getenv("WORKER_TIMEOUT_SEC", "120"))
    worker_max_retries: int = int(os.getenv("WORKER_MAX_RETRIES", "2"))
    job_store_path: str = os.getenv("JOB_STORE_PATH", "storage/temp/jobs.json")
    queue_backend: str = os.getenv("QUEUE_BACKEND", "json").lower()
    redis_url: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    redis_queue_key: str = os.getenv("REDIS_QUEUE_KEY", "voice_ai_bot:jobs")
    redis_brpop_timeout: int = int(os.getenv("REDIS_BRPOP_TIMEOUT", "5"))
    enable_inline_worker: bool = os.getenv("ENABLE_INLINE_WORKER", "1") == "1"
    input_dir: str = "storage/input"
    output_dir: str = "storage/output"
    temp_dir: str = "storage/temp"

    def piper_models_by_lang(self) -> dict[str, str]:
        from pathlib import Path

        out: dict[str, str] = {}
        for code, path in (
            ("es", self.piper_model_es),
            ("uk", self.piper_model_uk),
            ("de", self.piper_model_de),
        ):
            if path and Path(path).is_file():
                out[code] = path
        return out


settings = Settings()


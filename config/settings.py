import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


load_dotenv(Path(__file__).resolve().parents[1] / ".env")


def _default_piper_binary() -> str:
    env_piper = os.getenv("PIPER_BINARY")
    if env_piper:
        return env_piper
    installed_piper = Path(r"C:\PIPER\piper.exe")
    if installed_piper.is_file():
        return str(installed_piper)
    local_piper = Path(".venv") / "Scripts" / "piper.exe"
    if local_piper.is_file():
        return str(local_piper)
    return "piper"


def _default_piper_model() -> str:
    env_model = os.getenv("PIPER_MODEL_PATH")
    if env_model:
        return env_model
    installed_model = Path(r"C:\PIPER\models\ukrainian\model.onnx")
    if installed_model.is_file():
        return str(installed_model)
    return "models/piper/ukraine/model.onnx"


def _default_piper_model_uk() -> str:
    env_model = os.getenv("PIPER_MODEL_UK")
    if env_model:
        return env_model
    installed_model = Path(r"C:\PIPER\models\ukrainian\model.onnx")
    if installed_model.is_file():
        return str(installed_model)
    return "models/piper/ukraine/model.onnx"


@dataclass
class Settings:
    telegram_bot_token: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    default_target_lang: str = os.getenv("DEFAULT_TARGET_LANG", "uk")
    source_lang: str = os.getenv("SOURCE_LANG", "en")
    whisper_model_size: str = os.getenv("WHISPER_MODEL_SIZE", "small")
    whisper_compute_type: str = os.getenv("WHISPER_COMPUTE_TYPE", "int8")
    piper_binary: str = _default_piper_binary()
    piper_model_path: str = _default_piper_model()
    piper_model_es: str = os.getenv("PIPER_MODEL_ES", "")
    piper_model_uk: str = _default_piper_model_uk()
    piper_model_de: str = os.getenv("PIPER_MODEL_DE", "")
    telegram_audio_format: str = os.getenv("TELEGRAM_AUDIO_FORMAT", "ogg")
    send_transcription_text: bool = os.getenv("SEND_TRANSCRIPTION_TEXT", "1") == "1"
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
    metrics_dump_path: str = os.getenv("METRICS_DUMP_PATH", "storage/temp/metrics.json")
    metrics_dump_interval_sec: int = int(os.getenv("METRICS_DUMP_INTERVAL_SEC", "30"))
    stuck_job_timeout_sec: int = int(os.getenv("STUCK_JOB_TIMEOUT_SEC", "300"))
    stuck_job_recovery_enabled: bool = os.getenv("STUCK_JOB_RECOVERY_ENABLED", "1") == "1"

    def piper_models_by_lang(self) -> dict[str, str]:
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


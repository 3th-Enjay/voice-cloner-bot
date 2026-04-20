import logging


def get_logger(name: str = "voice_ai_bot") -> logging.Logger:
    logging.basicConfig(level=logging.INFO)
    return logging.getLogger(name)


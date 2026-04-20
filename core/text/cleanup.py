"""Normalize ASR output before translation."""

import re


def clean_transcription(text: str) -> str:
    """
    Collapse whitespace, strip bracketed noise markers, drop empty parentheticals.
    Keeps punctuation that Argos can consume.
    """
    t = " ".join(text.strip().split())
    t = re.sub(r"\[.*?\]", "", t)
    t = re.sub(r"\(\s*\)", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t

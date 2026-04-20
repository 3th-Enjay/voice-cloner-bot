from core.asr.whisper_cpu import WhisperCPU


def test_batch_transcribe_returns_one_output_per_file():
    asr = WhisperCPU(model_size="small")
    asr.transcribe = lambda path: f"text:{path}"  # type: ignore[method-assign]
    files = ["a.wav", "b.wav"]  # noqa: PLW2901
    results = asr.batch_transcribe(files)
    assert len(results) == len(files)


def test_cleanup_text_collapses_extra_whitespace():
    assert WhisperCPU._cleanup_text("  hello   world \n from\tasr ") == "hello world from asr"

class PipelineError(RuntimeError):
    """Base class for user-visible pipeline failures."""


class NoSpeechDetectedError(PipelineError):
    """Raised when ASR completes without usable speech text."""

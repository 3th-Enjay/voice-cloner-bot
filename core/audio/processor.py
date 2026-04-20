from core.audio.postprocessing import AudioPostprocessor
from core.audio.preprocessing import AudioPreprocessor


class AudioProcessor(AudioPreprocessor, AudioPostprocessor):
    """
    Unified audio adapter used by the pipeline.
    """


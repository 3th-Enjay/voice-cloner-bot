from core.audio.ffmpeg_utils import convert_to_wav


class AudioPreprocessor:
    def convert_to_wav(self, input_audio: str) -> str:
        return convert_to_wav(input_audio)


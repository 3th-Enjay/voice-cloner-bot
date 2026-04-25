from faster_whisper import WhisperModel

model = WhisperModel("base", compute_type="int8")

segments, info = model.transcribe("test.wav")

for segment in segments:
    print(segment.text)

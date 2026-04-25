# Start Guide

Use this file for day-to-day startup of the bot and engine.

## 1. Open The Project

Open the repo root:

```powershell
cd C:\voice-cloner-bot
```

## 2. Activate The Python Environment

Activate the local venv:

```powershell
.\.venv\Scripts\Activate.ps1
```

Confirm Python:

```powershell
python --version
```

Expected:

```text
Python 3.10.6
```

## 3. Make Sure Required Local Tools Exist

The bot currently expects:
- `ffmpeg` available in PATH
- `C:\PIPER\piper.exe`
- `C:\PIPER\models\ukrainian\model.onnx`
- `.env` present in repo root

## 4. Check The .env File

Important values:

```env
TELEGRAM_BOT_TOKEN=...
DEFAULT_TARGET_LANG=uk
SOURCE_LANG=en
PIPER_BINARY=C:\PIPER\piper.exe
PIPER_MODEL_PATH=C:\PIPER\models\ukrainian\model.onnx
PIPER_MODEL_UK=C:\PIPER\models\ukrainian\model.onnx
SEND_TRANSCRIPTION_TEXT=1
ENABLE_INLINE_WORKER=1
```

If `TELEGRAM_BOT_TOKEN` is empty, the bot will not start.

## 5. Optional: Install / Refresh Argos Models

Run:

```powershell
python scripts\download_models.py
```

This currently installs:
- `en -> es`
- `en -> uk`
- `en -> de`
- `uk -> en`

Important:
- `en -> uk` works
- `uk -> en` is installed but not reliable in this environment

## 6. Start The Bot

Run:

```powershell
python run.py
```

If everything is correct, the Telegram bot and inline worker will start together.

## 7. How To Use The Bot

### English Voice To Ukrainian Voice

In Telegram:

1. Send `/start`
2. Send `/lang uk`
3. Send an English voice note

Expected:
- transcript text reply
- Ukrainian voice reply

### Text To Voice

In Telegram:

1. Send `/lang uk`
2. Type a normal text message

Expected:
- Ukrainian voice note reply

### Voice To English Text

In Telegram:

1. Send `/lang en`
2. Send or forward a voice note

Expected:
- English text reply

Note:
- this path currently relies on Whisper translation mode rather than Argos `uk -> en`

## 8. Quick Local Verification Commands

### Verify Full Local Pipeline

```powershell
@'
from services.pipeline_runtime import get_pipeline
pipeline = get_pipeline()
print(pipeline.run('tests/test.wav', 'uk'))
'@ | python -
```

### Verify Text To Speech Path

```powershell
@'
from services.pipeline_runtime import synthesize_text
print(synthesize_text('Hello from text to speech', 'uk'))
'@ | python -
```

## 9. If The Bot Does Not Respond

Check these first:
- bot token exists in `.env`
- `ffmpeg` is installed
- Piper exists at `C:\PIPER\piper.exe`
- Ukrainian Piper model exists
- Argos `en -> uk` is installed

Then restart:

```powershell
python run.py
```

## 10. Current Reliability Notes

Reliable:
- English voice -> Ukrainian voice
- text -> Ukrainian voice
- forwarded voice handling
- transcript text replies

Not fully reliable:
- Argos `uk -> en`

If Ukrainian voice -> English text is important, use the current Whisper translation fallback and treat results as something to validate.

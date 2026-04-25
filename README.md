# Voice AI Bot

CPU-first Telegram voice translation bot for local Windows use.

It uses:
- `faster-whisper` for speech-to-text
- `argostranslate` for offline translation where available
- `Piper` for text-to-speech
- `ffmpeg` for audio conversion and export

## Project Description

This project is a Telegram bot that accepts voice notes or text and returns translated output in a practical voice workflow.

The main goal right now is to support:
- English text or voice -> Ukrainian voice reply
- Ukrainian voice note -> English text reply

The bot is designed to run locally with a Python virtual environment and local speech tools installed on Windows.

## Current Capabilities

### Working Flows

- English voice note -> transcript text + Ukrainian voice reply
- Forwarded English voice note -> transcript text + Ukrainian voice reply
- English text -> Ukrainian voice note reply
- English text -> Spanish or German voice reply if the matching Piper model is installed
- Ukrainian voice note with target language `en` -> English text reply

### Language Modes

- `uk`: English text or voice -> Ukrainian voice
- `en`: Ukrainian voice -> English text
- `es`: English text or voice -> Spanish voice if configured
- `de`: English text or voice -> German voice if configured

### Current Limitations

- `uk -> en` via Argos is not reliable in this environment
- English text reply from Ukrainian voice currently depends on Whisper translation mode
- Spanish and German need verified Piper models before they should be treated as production-ready
- `pytest` is not currently installed in the local venv

## Project Structure

Important entry points:
- `run.py` starts the Telegram bot
- `run_worker.py` is the separate worker entry for Redis-based deployments
- `guide.md` is the repo source of truth
- `start.md` is the day-to-day startup guide

## Getting Started

### 1. Clone and Open the Project

```powershell
cd C:\voice-cloner-bot
```

### 2. Create or Activate the Virtual Environment

```powershell
.\.venv\Scripts\Activate.ps1
```

Check Python:

```powershell
python --version
```

Expected version:

```text
Python 3.10.6
```

### 3. Install Dependencies

```powershell
pip install -r requirements.txt
```

### 4. Make Sure Local Tools Exist

The current setup expects:
- `ffmpeg` available in `PATH`
- `C:\PIPER\piper.exe`
- `C:\PIPER\models\ukrainian\model.onnx`
- a repo-root `.env` file

### Windows Installation Notes for `ffmpeg` and `Piper`

#### Install `ffmpeg`

1. Download a Windows build of `ffmpeg`.
2. Extract it to a stable folder such as `C:\ffmpeg`.
3. Add the `bin` folder to your `PATH`.

Example expected path:

```text
C:\ffmpeg\bin\ffmpeg.exe
```

Verify installation:

```powershell
ffmpeg -version
```

#### Install `Piper`

1. Download the Windows `Piper` binary.
2. Extract it to:

```text
C:\PIPER
```

3. Make sure this file exists:

```text
C:\PIPER\piper.exe
```

4. Create a model folder such as:

```text
C:\PIPER\models\ukrainian
```

5. Put the Ukrainian model files there:

```text
C:\PIPER\models\ukrainian\model.onnx
C:\PIPER\models\ukrainian\model.onnx.json
```

The current project defaults are already set up to use those Windows paths.

### 5. Configure Environment Variables

Create or update `.env` in the project root:

```env
TELEGRAM_BOT_TOKEN=your_bot_token
DEFAULT_TARGET_LANG=uk
SOURCE_LANG=en
WHISPER_MODEL_SIZE=small
WHISPER_COMPUTE_TYPE=int8
PIPER_BINARY=C:\PIPER\piper.exe
PIPER_MODEL_PATH=C:\PIPER\models\ukrainian\model.onnx
PIPER_MODEL_UK=C:\PIPER\models\ukrainian\model.onnx
SEND_TRANSCRIPTION_TEXT=1
ENABLE_INLINE_WORKER=1
QUEUE_BACKEND=json
```

## Optional Setup

### Install Argos Language Packages

```powershell
python scripts\download_models.py
```

This currently installs:
- `en -> es`
- `en -> uk`
- `en -> de`
- `uk -> en`

## Run the Project

### Start the Bot

```powershell
python run.py
```

With the current defaults:
- the Telegram bot starts
- the inline worker starts in the same process
- queued voice jobs are processed locally

### Start the Separate Worker

Only use this when switching to Redis-based queue mode:

```powershell
python run_worker.py
```

## How to Use the Bot

### English Text to Ukrainian Voice

1. Start the bot with `/start`
2. Choose `Ukrainian` or run `/lang uk`
3. Send plain English text

Expected result:
- Ukrainian voice reply

### English Voice to Ukrainian Voice

1. Choose `Ukrainian` or run `/lang uk`
2. Send an English voice note

Expected result:
- transcript text reply
- Ukrainian voice reply

### Ukrainian Voice to English Text

1. Choose `English` or run `/lang en`
2. Send a Ukrainian voice note

Expected result:
- English text reply
- no voice file in this mode

## Quick Local Verification

### Verify the Voice Pipeline

```powershell
@'
from services.pipeline_runtime import get_pipeline
pipeline = get_pipeline()
print(pipeline.run('tests/test.wav', 'uk'))
'@ | python -
```

### Verify Text-to-Speech

```powershell
@'
from services.pipeline_runtime import synthesize_text
print(synthesize_text('Hello from text to speech', 'uk'))
'@ | python -
```

## Troubleshooting

If the bot does not respond, check:
- `TELEGRAM_BOT_TOKEN` is set in `.env`
- `ffmpeg` is installed and available
- `Piper` exists at `C:\PIPER\piper.exe`
- the Ukrainian Piper model exists
- Argos `en -> uk` is installed

Then restart:

```powershell
python run.py
```

## Notes

- `guide.md` should be treated as the source of truth for current behavior
- `.env` is used for local configuration
- local model binaries and runtime files should not be committed to Git

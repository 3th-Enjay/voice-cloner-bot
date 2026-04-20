# Voice AI Bot — Reference Guide

**Purpose:** Single source of truth for this repository. If anything here disagrees with the code, **trust the code** and update this document.

**Stack:** CPU-first Telegram voice bot — `faster-whisper` (ASR) → Argos Translate → Piper TTS → optional RVC stub → ffmpeg export. Python 3.10+ compatible; pinned deps in `requirements.txt`.

---

## 1. Implementation phases (status)

| Phase | Status | Scope |
|-------|--------|--------|
| 0 | Done | Planning, constraints |
| 1 | Done | Repo scaffold, config, interfaces |
| 2 | Done | CPU pipeline, ffmpeg audio, adapters, tests |
| 3 | In progress | Telegram: voice download, queue, worker reply, `/start` `/help` `/lang`, per-chat language (`apps/telegram_bot/lang_prefs.py`); optional: persist prefs, richer errors |
| 4 | Pending | Hardening, broader tests, observability |
| 5 | Pending | Multi-process at scale, DLQ, metrics, optional GPU RVC offload |

**Rule of thumb:** stubs/new folders → Phase 1; ASR/TTS/translate/ffmpeg logic → Phase 2; Telegram wiring → Phase 3; reliability → Phase 4; external scale → Phase 5.

---

## 2. End-to-end flow

```text
Telegram voice (.ogg)
  → download → 16 kHz mono WAV → normalize
  → Whisper (CPU) → text cleanup
  → Argos (offline) → Piper TTS → normalize
  → optional RVC (stub) → post-process (trim/limit) → OGG/MP3
  → queue worker sends voice back
```

**MVP:** Whisper → translate → Piper → return. Keep `ENABLE_RVC=0` until a real RVC engine exists.

**Rules:** Do not run the full pipeline inside the Telegram handler thread — enqueue a job; worker runs `services/pipeline_runtime.process_job`. Handlers stay async and light.

---

## 3. Repository layout

```text
voice-cloner-bot/
├── apps/telegram_bot/
│   ├── bot.py              # polling, optional inline JobQueue tick
│   ├── dispatcher.py     # CommandHandler, CallbackQueryHandler, VOICE
│   ├── handlers.py       # /start, /help, /lang, voice → enqueue
│   ├── keyboards.py
│   ├── lang_prefs.py     # per-chat target lang in application.bot_data
│   └── config.py         # TELEGRAM_BOT_TOKEN
├── core/
│   ├── interfaces/       # ASR, Translator, TTS, RVC protocols
│   ├── pipeline/         # orchestrator.py (VoicePipeline), processor, state
│   ├── asr/whisper_cpu.py
│   ├── translation/argos_translator.py
│   ├── tts/piper_tts.py
│   ├── rvc/              # inference stub; loader, voice_model
│   ├── text/cleanup.py
│   └── audio/            # ffmpeg_utils, preprocessing, postprocessing, processor
├── services/
│   ├── queue.py          # backend factory: JSON file or Redis
│   ├── job_store.py
│   ├── redis_queue.py
│   ├── pipeline_runtime.py
│   ├── worker.py
│   └── logger.py
├── config/settings.py, config/languages.py
├── scripts/setup_env.py, download_models.py, install_dependencies.sh
├── storage/input|output|temp, models/rvc, models/piper (paths only)
├── tests/                # see section 10
├── run.py                # start Telegram bot
├── run_worker.py         # external worker (Redis only)
├── requirements.txt
└── README.md
```

---

## 4. Entry points

| Command | Role |
|---------|------|
| `python run.py` | Telegram bot: enqueue on voice; if `ENABLE_INLINE_WORKER=1`, `bot.py` runs a repeating job that dequeues and processes |
| `python run_worker.py` | Requires `QUEUE_BACKEND=redis` + `TELEGRAM_BOT_TOKEN`; BRPOP loop, pipeline, `send_voice`. Use `ENABLE_INLINE_WORKER=0` on the bot to avoid double consumption |

---

## 5. Configuration (`config/settings.py`)

**Telegram:** `TELEGRAM_BOT_TOKEN` (required to run bot)

**Languages:** `DEFAULT_TARGET_LANG` (`es` default), `SOURCE_LANG` (Argos from-code, default `en`)

**Whisper:** `WHISPER_MODEL_SIZE`, `WHISPER_COMPUTE_TYPE` (e.g. `int8`)

**Piper:** `PIPER_BINARY`, `PIPER_MODEL_PATH`, optional per-target `PIPER_MODEL_ES`, `PIPER_MODEL_UK`, `PIPER_MODEL_DE`

**Audio / export:** `TELEGRAM_AUDIO_FORMAT` (`ogg`|`mp3`), `ENABLE_SPEECH_POSTPROCESS`, `input_dir`, `output_dir`, `temp_dir`

**RVC:** `ENABLE_RVC`, `RVC_MODEL_PATH`, `RVC_INDEX_PATH` — current `core/rvc/inference.py` is an **identity stub** (pass-through paths)

**Worker:** `WORKER_TIMEOUT_SEC`, `WORKER_MAX_RETRIES`

**Queue:** `QUEUE_BACKEND` (`json`|`redis`), `JOB_STORE_PATH`, `REDIS_URL`, `REDIS_QUEUE_KEY`, `REDIS_BRPOP_TIMEOUT`, `ENABLE_INLINE_WORKER`

---

## 6. Core pipeline

**Authoritative implementation:** `core/pipeline/orchestrator.py` — class `VoicePipeline`.

Steps: `convert_to_wav` → `normalize` → `transcribe` → `clean_transcription` (`core/text/cleanup.py`) → `translate` → `synthesize` → `normalize` → optional `rvc.apply_voice` → `postprocess` → `export`.

**Target languages** for Argos/Telegram: `uk`, `es`, `de` — see `config/languages.py`. Translator rejects unknown codes.

**Error boundaries (required behaviour):** Each pipeline stage (ASR, translation, TTS, audio I/O) **must raise controlled exceptions** on failure (clear message, no bare `pass`). The worker **must** catch these, mark the job `failed` (per **§15** schema), persist `error`, and surface a user-visible message — **do not** let the worker process exit silently on pipeline errors. See **§20**.

---

## 7. Services layer

- **`services/pipeline_runtime.py`** — builds `VoicePipeline` (WhisperCPU, ArgosTranslator, PiperTTS, AudioProcessor, optional RVC).
- **`services/queue.py`** — `enqueue_job`, `dequeue_job`, `dequeue_job_blocking`, job helpers (`prepare_job`, `mark_*`, `should_retry`).
- **Backends:** `JsonJobStore` (default `storage/temp/jobs.json`) or `RedisJobQueue` when `QUEUE_BACKEND=redis`.
- **`apps/telegram_bot/bot.py`** — `run_worker_tick`: timeout, retries, **`send_voice` / error messages from the worker** — this is **Option A (direct delivery)**; see **§16**.

---

## 8. Telegram behavior

- **Commands:** `/start`, `/help`, `/lang` (args or inline keyboard). Per-chat language stored in `context.application.bot_data` via `lang_prefs.py` (in-memory until restart).
- **Voice:** downloads to `storage/input`, enqueues job with `chat_id`, `audio`, `lang`.

Implementation files: `handlers.py`, `dispatcher.py`, `bot.py`.

**Expected user-facing behaviour** (contract for Phase 3+; avoid UX drift): see **§19**.

---

## 9. Scripts

| Script | Purpose |
|--------|---------|
| `scripts/setup_env.py` | Creates storage/model dirs; warns if `ffmpeg` missing |
| `scripts/download_models.py` | Installs Argos packages en→es, en→uk, en→de (network) |
| `scripts/install_dependencies.sh` | `pip install -r requirements.txt` |

**Host deps:** `ffmpeg` on PATH; Piper CLI on PATH; Argos models via script; Piper `.onnx` voices placed per `PIPER_MODEL_*`.

---

## 10. Tests

`tests/test_pipeline.py`, `test_asr.py`, `test_translation.py`, `test_tts.py`, `test_text_cleanup.py`, `test_queue.py`, `test_job_store.py`, `test_redis_queue.py`, `test_lang_prefs.py`

---

## 11. Dependencies

See **`requirements.txt`** (includes e.g. `python-telegram-bot`, `faster-whisper`, `argos-translate`, `ffmpeg-python`, `redis`, pinned `torch` stack). No `fairseq` / no Gradio in scope.

---

## 12. Design constraints

- CPU-first; no CUDA requirement for the default path.
- Modular interfaces under `core/interfaces/`; swap implementations without rewriting the orchestrator.
- RVC is optional and currently a stub — do not block MVP on it.

---

## 13. Scaling options (future)

- **Single process:** JSON queue + inline worker tick.
- **Multi-worker:** Redis queue + N× `run_worker.py`, bot with `ENABLE_INLINE_WORKER=0`.
- **Later:** streaming ASR/TTS, cloud GPU for RVC, SaaS API — not implemented in this repo yet.

**Product ideas** (dashboard, CRM, monetization) are **not** the same as the phase table in section 1 — track them separately.

---

## 14. Notes for AI agents

- Prefer editing **`config/settings.py`**, **`services/pipeline_runtime.py`**, and **`core/pipeline/orchestrator.py`** over duplicating pipeline logic.
- After structural changes, update **section 3** (layout) and **section 5** (env vars) in this file.
- Do not add second “master prompts” or duplicate pipeline descriptions elsewhere; extend this guide if needed.
- Voice jobs must stay **enqueued** from handlers; heavy work stays in worker / `asyncio.to_thread` paths already used in `bot.py` / `run_worker.py`.

---

## 15. Job store schema (canonical contract)

Every component that touches the queue (enqueue, worker, delivery, debugging) should converge on **one** job shape. Lock this contract so retries, observability, and Telegram delivery stay consistent.

**Canonical job object:**

```text
job = {
  "id": str,                    # unique job identifier
  "chat_id": int,                # Telegram chat for replies
  "audio": str,                  # path to input audio file
  "lang": str,                   # target language code (e.g. uk | es | de)
  "status": str,                 # "queued" | "processing" | "done" | "failed"
  "result": str | None,          # path to final output audio after success
  "error": str | None,           # human-readable or diagnostic error after failure
  "retries": int,                # number of retry attempts consumed
  "created_at": float,           # Unix timestamp
  "updated_at": float            # Unix timestamp (touch on every state transition)
}
```

**Why this matters**

- **Debugging:** You can grep logs by `id`, inspect `status` / `error` / timestamps without guessing which dict keys exist.
- **Safe retries:** `retries` + explicit `status` transitions prevent double-send or infinite loops.
- **Consistent delivery:** Worker and (if adopted) **Option B** pollers agree on where `result` lives and when `status` becomes `done`.

*Implementation note:* Until the codebase is fully aligned with this schema, treat this section as the **target contract** for Phase 4 hardening.

---

## 16. Delivery architecture — Option A (current) vs Option B (future)

### Option A — direct send from worker (**current MVP**)

1. Worker dequeues a job.  
2. Worker runs the pipeline, writes output, sets `status` → `done` (or `failed`).  
3. Worker calls Telegram **`send_voice`** / **`send_message`** immediately.

**Why keep it:** Fewest moving parts, lowest latency, fine for single-bot + single-worker setups.

### Option B — worker completes; bot delivers (**future**)

1. Worker processes the job → writes `result` → sets `status` → `done` (**no** Telegram API call in the worker).  
2. Bot process periodically polls the job store (or a “completed” index) for `status == "done"` and `result` not yet acknowledged.  
3. Bot sends the voice, then marks the job as **delivered** (or deletes archive per policy).

| Pros | Cons |
|------|------|
| Retry-safe delivery independent of worker lifetime | Extra polling / state machine in the bot |
| Decouples CPU workers from Telegram rate limits | More code paths and failure modes to test |
| Easier horizontal scaling (workers don’t hold bot tokens) | Slight delay until bot tick picks up the job |

Use **Option A** until delivery reliability or multi-tenant scaling demands **Option B**.

---

## 17. File lifecycle rules (`storage/`)

Without explicit cleanup, **disk fills**, temp paths collide, and **debugging becomes impossible**. Adopt these rules in implementation (Phase 4):

| Location | Rule |
|----------|------|
| **`storage/temp/`** | Delete **immediately** after the pipeline finishes — **success or failure** (intermediate WAVs, ffmpeg scratch). |
| **`storage/input/`** | Delete the downloaded input **after** the job reaches terminal state **`done`** or **`failed`**. |
| **storage/output/** | Delete the final artifact **after** successful Telegram delivery **or** after a configurable **TTL** (e.g. 10 minutes) if delivery is deferred or fails retry. |

**Warning:** Omitting lifecycle management will exhaust disk on busy bots and make incident reproduction harder.

---

## 18. Redis queue reliability (Phase 4 note)

With **`BRPOP` / `LPOP`**-style consumption, if a **worker crashes after popping a job but before finishing**, that job can be **lost** (it never reappears on the queue).

**Future improvement (Phase 4):** Use **`RPOPLPUSH`** (or equivalent) to atomically move a job from a **pending** list to a **processing** list; on success **`LREM`** the processing entry and proceed; on timeout or crash, a watchdog can return stuck jobs to pending. Document this when implementing reliable multi-worker production.

---

## 19. Telegram UX — expected behaviour

Define this flow so product and code do not drift:

1. User sends a **voice message**.  
2. Bot replies **`Processing...`** **immediately** (or equivalent short acknowledgement — **before** heavy work).  
3. On **success:** bot sends the **translated audio** (voice note or agreed format).  
4. On **failure:** bot sends a **descriptive error message** (not a generic “error”).

**Edge cases**

| Situation | Expected response |
|-----------|-------------------|
| Unsupported target language | Clear error message; prompt `/lang`. |
| Empty transcription | Fallback message (“No speech detected” or similar); do not send empty TTS. |
| Long processing | Optional interim message (e.g. **`Still working...`**) before timeout — especially on CPU-heavy clips. |

---

## 20. Pipeline error boundaries

- ASR, translation, TTS, and ffmpeg stages **must** signal failure with **controlled exceptions** (typed or wrapped with a clear `str` for `job["error"]`).  
- The **worker** is the outer boundary: catch, set **`status` = `failed`**, set **`error`**, bump **`updated_at`**, optionally retry per policy — **never** swallow exceptions without updating job state and logs.  
- Avoid silent crashes: if the process dies, combine with **§18** queue hardening in Phase 4.

---

## 21. Logging requirements

`services/logger.py` exists; production behaviour **must** still emit structured logs at minimum at:

| Event | Content |
|-------|---------|
| **Job received** | `id`, `chat_id`, `lang` (paths redacted or shortened if sensitive) |
| **Job started** | `id`, transition to `processing` |
| **Job completed** | `id`, `result` path or summary |
| **Job failed** | `id`, full error / stack summary |

**Why:** With multiple concurrent users, logs are the first place you diagnose stuck jobs, duplicate sends, and Argos/Piper/ffmpeg failures. Missing any of the four events makes on-call debugging guesswork.

Align log lines with the **`id`** field from **§15** once the schema is implemented end-to-end.

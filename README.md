# SpeakUp

**SpeakUp** is an English speaking-practice app that runs in your browser, on your own computer.
Record yourself speaking about a topic, get an accurate transcript using OpenAI Whisper, and receive detailed feedback on your fluency, vocabulary, grammar, and confidence. Recordings, transcripts, and practice history are stored on your machine. When OpenAI transcription is enabled (an `OPENAI_API_KEY` is set), each session's audio is sent to OpenAI for transcription; without a key, everything runs locally.

---

## Features

| Feature | Status |
|---|---|
| Web app in your browser, running locally (`python webapp.py`) | ✅ |
| Random topic assignment (140 topics, 14 categories) with talking-point hints | ✅ |
| Local email/password accounts with separate progress | ✅ |
| Microphone recording with camera preview | ✅ |
| Speech transcription (OpenAI Whisper API) | ✅ |
| Local speech transcription (faster-whisper) | ✅ |
| Fluency, vocabulary, grammar, confidence scoring with tips | ✅ |
| Progress dashboard with charts | ✅ |
| Daily goals and practice streaks | ✅ |
| 13 achievements | ✅ |
| Session history with full results | ✅ |
| Data export (CSV / JSON) | ✅ |
| Database backup | ✅ |
| Offline practice mode with local transcription | ✅ |
| Automatic fallback to local transcription if OpenAI is unavailable | ✅ |
| 10-minute recording cap with wrap-up warning (configurable) | ✅ |

---

## Quick Start

### Prerequisites

- Python 3.12 or newer
- Windows 10/11 (macOS and Linux work but are not the primary target)
- A microphone (a webcam is optional)
- A recent Chrome, Edge or Firefox

### Install

```powershell
# Clone or extract the project
cd SpeakUp

# Create a virtual environment (recommended)
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt
```

### Run it

```powershell
python webapp.py
```

Or double-click **`Start SpeakUp.bat`**. SpeakUp opens at <http://127.0.0.1:5000> in your default browser. The server only listens on this computer (`127.0.0.1`), so other devices on your network can't reach it. Allow microphone access when the browser asks. Press **Ctrl+C** in the console window to stop it.

Options: `--port 8080` to use another port, `--no-browser` to skip opening a tab.

On first launch, SpeakUp will:
1. Create a local SQLite database (`speakup.db`)
2. Seed 140 practice topics
3. Let you sign up with a display name, email, and password, or sign in
4. Show a short introduction on the dashboard

### Local Accounts

Accounts are stored on this device and work offline; they do not sync across devices. Each account has its own practice history, topic progress, achievements, and preferences. Use **Sign out** in the sidebar to change accounts. Passwords are stored as salted PBKDF2 hashes. When upgrading from an older version, sign up with the same display name to attach the account to that profile and keep its history.

---

## Configuration

Copy `.env.example` to `.env` and adjust as needed:

```
# Required for the default OpenAI Whisper transcription backend.
# Keep your API key in .env only; never commit it.
# OPENAI_API_KEY=sk-...
# TRANSCRIPTION_BACKEND=openai_whisper
# OPENAI_WHISPER_MODEL=whisper-1

# Optional local/offline transcription instead
# TRANSCRIPTION_BACKEND=faster_whisper
# WHISPER_MODEL_SIZE=base

# Fall back to local transcription when no key is set or the API fails
# TRANSCRIPTION_LOCAL_FALLBACK=1

# Recordings stop automatically after this many seconds (0 = no cap)
# MAX_SPEAKING_DURATION=600

# Test mode — fixed transcript, no model download
# SPEAKUP_TEST_MODE=1
```

OpenAI Whisper is the default transcription provider. It needs an API key and an internet connection, and it uploads each session's audio to OpenAI. If no key is set, SpeakUp uses local transcription (faster-whisper) instead; if the API call fails (network loss, outage, file over 25 MB), the session is retried locally. Set `TRANSCRIPTION_LOCAL_FALLBACK=0` to disable this. To keep all audio on the device, set `TRANSCRIPTION_BACKEND=faster_whisper`. The local model is downloaded from Hugging Face on first use (about 150 MB for `base`) unless `WHISPER_MODEL_PATH` points to a local copy.

---

## Architecture

```
webapp.py                     Entry point
speakup/
├── config/settings.py        Centralised configuration
├── database/
│   ├── models.py             SQLAlchemy ORM (6 tables)
│   ├── connection.py         Engine + session factory
│   └── repository.py         All database queries
├── services/
│   ├── word_service.py       Topic assignment, no-repeat logic
│   ├── transcription_service.py  OpenAI Whisper + local provider integration
│   ├── analysis_service.py   Speech scoring pipeline
│   ├── feedback_service.py   Local + LLM feedback providers (not connected yet)
│   ├── data_service.py       Export, backup and deletion
│   ├── progress_service.py   Dashboard data aggregation
│   └── gamification_service.py  Achievements, streaks, goals
└── web/                      Browser app (Flask)
    ├── views.py              Pages and JSON endpoints
    ├── processing.py         Background transcription + analysis of uploads
    └── templates/, static/   HTML, CSS and JavaScript (no external CDNs)
```

---

## Test Mode

Try the app without downloading a speech model. Every recording gets the same sample transcript:

```powershell
$env:SPEAKUP_TEST_MODE=1
python webapp.py
```

Or run the test suite (fully offline):

```powershell
pip install -r requirements-dev.txt
python -m pytest tests/ -v
```

---

## Data & Privacy

- **Runs locally by default.** Nothing leaves your machine unless you set `OPENAI_API_KEY`; then session audio is sent to OpenAI for transcription.
- Local accounts separate practice data but do not provide cloud sync or password recovery. Anyone with access to the database file can potentially access local data.
- Data location: `speakup.db`, `recordings/`, `backups/` and `speakup.log` in the project folder.
- Audio is saved to `recordings/YYYY/MM/session_<id>.wav`. The camera is only a preview and is never saved.
- A recording that couldn't be transcribed or scored stays under **History → Waiting for feedback**, where you can try again.
- SQL logging is off by default. `LOG_SQL=1` turns it on for debugging; values such as emails and transcripts are always hidden.
- **Settings → Data & privacy** lets you export your sessions (CSV or JSON), back up the database, delete your recordings, or delete all your practice data.
- To restore a backup: stop SpeakUp, delete `speakup.db`, `speakup.db-wal` and `speakup.db-shm`, then copy the backup into the project folder as `speakup.db`. Recordings aren't part of the backup.
- The former desktop app kept its data in `%LOCALAPPDATA%\SpeakUp`. This version doesn't read that folder.

---

## Offline Operation

SpeakUp can work completely offline once the local transcription model is available:

| Component | Offline? | Notes |
|---|---|---|
| Topic assignment | ✅ | Built-in JSON dataset |
| Recording | ✅ | Recorded by your browser, saved on this computer |
| Transcription | ⚠️ | OpenAI Whisper requires internet and an API key and uploads audio; faster-whisper runs locally and is used automatically as a fallback |
| Speech analysis | ✅ | Pure Python, no external calls |
| Local feedback | ✅ | Rule-based, no API |
| Dashboard/History | ✅ | Local SQLite only |
| Achievements/Goals | ✅ | Local SQLite only |

---

## Tests

The suite runs fully offline (no camera, microphone, network or model downloads) and runs automatically on GitHub for every push and pull request.

| File | Covers |
|---|---|
| `test_database.py` | Models, connection, repositories |
| `test_topics_and_sessions.py` | Topics, word pool, session lifecycle |
| `test_recording.py` | Storing finished recordings |
| `test_transcription.py` | Transcription providers and fallback |
| `test_speech_analysis.py` | Fluency, vocabulary, grammar, confidence |
| `test_dashboard.py` | Progress dashboard |
| `test_ai_feedback.py` | Local and LLM feedback |
| `test_gamification.py` | Streaks, achievements, goals |
| `test_production_readiness.py` | Project files, test mode, offline operation |
| `test_web.py` | Web app: accounts, CSRF, pages, recording pipeline and retries, per-user access |
| `test_data_controls.py` | Export, backup, deleting recordings and data |
| `test_privacy_and_local_time.py` | No personal data in logs; streaks and goals use local days |

---

## License

Private project — all rights reserved.

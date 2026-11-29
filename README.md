# StoryVerse — Intelligent Agentic Storytelling Platform

**StoryVerse** is an AI-powered digital storytelling platform built with Flask, MySQL, persistent Sentence-Transformers + FAISS RAG, Google Gemini API, an adaptive genre-driven UI, and a browser-native Voice AI system.

## Key Capabilities

- **Story Discovery & Immersion**: Search and filter by title, author, genre, language, trending reads, ratings, and personalized recommendations.
- **Distraction-Free Reader & AI Story Voice Reader**: Chapter navigation, reading progress persistence, font-size controls, Light/Sepia/Dark paper modes, chapter bookmarks, comments, and an integrated Voice Reader (`Play`, `Pause`, `Resume`, `Stop`, `Restart`, speed & voice selection, paragraph highlighting, and saved reading position).
- **Multi-Agent AI Architecture (`backend/agents/`)**:
  - **OrchestratorAgent**: Routes requests across specialist agents, coordinates multi-agent tasks, and maintains session conversation memory.
  - **StoryRecommendationAgent**: Ranks stories from MySQL using onboarding preferences, reading history, saved bookmarks, and novelty filtering.
  - **StoryAnalysisAgent**: Extracts source-grounded plot, key events, character descriptions, chapter summaries, genre/mood, and themes.
  - **AIReadingCompanionAgent**: Uses `all-MiniLM-L6-v2` + persistent `faiss-cpu` RAG indexes over story chapters to answer questions, summarize chapters, explain passages (including Tamil), and refuse unavailable chapters.
  - **AdaptiveThemeAgent**: Dynamically applies genre-tailored visual palettes (`Fantasy`, `Romance`, `Horror`, `Adventure`, `Mystery`, `Sci-Fi`).
  - **AIWritingAssistantAgent**: Assists authors (`ideas`, `continue`, `titles`, `description`, `characters`, `dialogue`, `grammar`, `outline`) with Voice Dictation and editable suggestions — never auto-publishing.

## Project Structure

```
app.py                    # Flask WSGI entrypoint
gunicorn.conf.py          # Production Gunicorn WSGI config
Dockerfile                # Production container (pre-caches all-MiniLM-L6-v2)
entrypoint.sh             # Idempotent DB init/seed + Gunicorn startup
railway.toml              # Railway deployment blueprint
render.yaml               # Render Blueprint with persistent /data disk
Procfile                  # Process definition
requirements.txt
.env.example
frontend/                 # Modular theme engine, galaxy particles, voice engine, motion
static/                   # Design tokens, themes, app styles, client controllers, SVG covers
templates/                # Jinja2 HTML pages
uploads/                  # Validated user-uploaded cover images (or /data/uploads in cloud)
backend/
  app.py                  # Flask factory, ProxyFix HTTPS support, logging, /health & /healthz
  config.py               # Environment config (MYSQL_URL / DATABASE_URL / SSL / storage dirs)
  agents/                 # Orchestrator + 5 specialized AI agents
  tools/                  # 8 reusable MySQL-backed agent tools
  routes/                 # Page & REST API blueprints
  models/                 # MySQL query models
  services/               # Gemini client, persistent FAISS RAG engine, rate limiter, uploads
  database/               # schema.sql, connection.py, init_db.py, seed.py
tests/                    # Python + MariaDB integration tests & Node VoiceEngine tests
```

## Local Setup

1. Install dependencies: `pip install -r requirements.txt`
2. Copy `.env.example` to `.env` and configure `MYSQL_*`, `FLASK_SECRET_KEY`, and optionally `GEMINI_API_KEY`.
3. Start MySQL/MariaDB and initialize/seed: `python -m backend.database.seed`
4. Run locally: `python app.py` and open `http://127.0.0.1:5000`.

## Cloud Deployment (GitHub `storyverse` → Service `storyverse`)

- **Application & Brand Name**: StoryVerse
- **GitHub Repository Name**: `storyverse`
- **Deployment / Service Name**: `storyverse` (preferred URL: `https://storyverse.[hosting-domain]`; if unavailable on a shared domain, ask for approval before using an alternative such as `storyverse-ai`)

1. **Push to GitHub (`storyverse`)**: Ensure `.env` stays untracked (`.gitignore` excludes `.env`, `uploads/cover_*`, and `data/`).
2. **Option A — Railway (Recommended)**:
   - Create a Railway project from your `storyverse` GitHub repo (`railway.toml` uses `Dockerfile`) and name the service `storyverse`.
   - Add a managed **MySQL** service in the same Railway project and link `MYSQL_URL` (or `MYSQLHOST`, `MYSQLPORT`, `MYSQLUSER`, `MYSQLPASSWORD`, `MYSQLDATABASE`).
   - Attach a persistent **Volume** mounted at `/data` (stores `/data/uploads`, `/data/faiss_indexes`, and `/data/backups`).
   - Set environment variables: `FLASK_SECRET_KEY`, `SESSION_COOKIE_SECURE=true`, `UPLOAD_FOLDER=/data/uploads`, `FAISS_INDEX_DIR=/data/faiss_indexes`, `BACKUP_DIR=/data/backups`, and optional `GEMINI_API_KEY`.
3. **Option B — Render Free Web Service (Free Testing, No Credit Card)**:
   - Deploy via `render.yaml` (`name: storyverse`, `plan: free`, `runtime: docker`, no paid disk).
   - Connect a free external MySQL-compatible database such as **TiDB Cloud Serverless** (5 GiB free, no credit card; set `MYSQL_URL` and `MYSQL_SSL=true`).
   - Note: Render Free provides **512 MB RAM**, **spins down after 15 min idle**, and uses an **ephemeral filesystem** (`/tmp/storyverse_data`), so uploaded cover files and cached FAISS indexes reset on restarts/redeploys (FAISS indexes rebuild automatically from MySQL; demo data re-seeds if DB is empty). Set `ENABLE_SENTENCE_TRANSFORMERS=false` if a heavy embedding batch exceeds 512 MB RAM to switch cleanly to lexical retrieval.
4. **HTTPS & Voice AI**: Both Railway and Render provide automatic HTTPS certificates, enabling browser `SpeechRecognition` (microphone permissions) and `SpeechSynthesis` securely. See [docs/PRODUCTION_OPERATIONS.md](docs/PRODUCTION_OPERATIONS.md) for backup, restore, and custom domain details.

## Demo Accounts (Seeded)
- **Author / Reader**: `maya@storyverse.local` / `StoryVerse123!`
- **Admin**: `admin@storyverse.local` / `AdminVerse123!`

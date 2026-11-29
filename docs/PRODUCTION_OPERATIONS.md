# StoryVerse — Permanent Production Operations & Recovery Runbook

## 1. Architecture & Naming Overview (Zero Local Dependencies)

- **Application & Service Name**: `StoryVerse` / `storyverse` (`https://storyverse.[hosting-domain]`; GitHub repo `storyverse`). If `storyverse` is unavailable on a shared domain, request approval before choosing an alternative such as `storyverse-ai`.

- **Compute**: Docker container running Gunicorn (`gunicorn.conf.py`, `gthread`, 1 worker × 4 threads, auto-recycling every 1,000 requests) behind platform HTTPS reverse proxy (`ProxyFix`).
- **Database**: Managed Cloud MySQL 8 (Railway MySQL, Aiven MySQL, or DigitalOcean Managed MySQL) with TLS enabled (`MYSQL_SSL=true`).
- **Persistent Volume (`/data`)**:
  - `/data/uploads` — User-uploaded story cover images (`UPLOAD_FOLDER`)
  - `/data/faiss_indexes` — Persisted per-story FAISS vector indexes and chunk metadata (`FAISS_INDEX_DIR`)
  - `/data/backups` — Application-level gzipped snapshots (`BACKUP_DIR`)
- **Pre-cached AI Embeddings**: `all-MiniLM-L6-v2` is baked into `/app/.cache/huggingface` during `docker build` so server restarts do not depend on external HuggingFace availability.

## 2. Custom Domain & Automatic HTTPS

1. In your hosting dashboard (**Railway → Service → Settings → Domains** or **Render → Service → Settings → Custom Domains**), add your domain (e.g., `storyverse.yourdomain.com`).
2. Add the DNS `CNAME` record provided by Railway/Render at your DNS registrar.
3. Let's Encrypt / platform-managed TLS issues and renews HTTPS certificates automatically.
4. Set `SESSION_COOKIE_SECURE=true` and `PUBLIC_BASE_URL=https://storyverse.yourdomain.com` in environment variables. Browser `SpeechRecognition` and microphone permissions require HTTPS.

## 3. Continuous Deployment from GitHub `production` Branch

1. Create a `production` branch (`git checkout -b production && git push -u origin production`).
2. Every push to `production` runs `.github/workflows/ci-deploy.yml` (MySQL 8 integration suite + Node `VoiceEngine` checks + Jinja2 template checks).
3. Render (`render.yaml` with `branch: production`, `autoDeploy: true`) or Railway (`production` branch trigger) automatically rebuilds and rolls out with `/healthz` readiness verification.

## 4. Backup & Recovery Policy (Important Reality Check)

No single hosting setup guarantees zero data loss under catastrophic failure without verified backups. StoryVerse uses a **two-layer backup strategy**:

1. **Managed MySQL Provider Automated Backups (Primary)**:
   - Enable daily automated snapshots and Point-in-Time Recovery (PITR) on your Managed MySQL provider (Aiven, DigitalOcean, or Railway Pro backups).
2. **Application-Level Gzipped Backups (`scripts/backup_db.py`)**:
   - Run daily via platform cron (or manual trigger before schema changes):
     ```bash
     python -m scripts.backup_db
     ```
   - Writes `storyverse_backup_YYYYMMDD_HHMMSSZ.json.gz` into `BACKUP_DIR` (`/data/backups`) and prunes archives older than `BACKUP_RETENTION_DAYS` (default `14`).
   - Copy backups off-volume periodically (e.g., to S3/R2/Backblaze B2) so a disk failure cannot affect both live data and local backups.

### Restoring from Backup

1. Inspect a backup safely without modifying the database (`--dry-run` default):
   ```bash
   python -m scripts.restore_db /data/backups/storyverse_backup_20261129_103000Z.json.gz
   ```
2. Perform an explicit restore (overwrites table rows inside a transaction):
   ```bash
   python -m scripts.restore_db /data/backups/storyverse_backup_20261129_103000Z.json.gz --confirm
   ```
3. **FAISS Recovery**: If `/data/faiss_indexes` is ever cleared or replaced, `StoryRAGEngine` automatically rebuilds any story's FAISS index from MySQL `chapters` on the next Reading Companion query.

## 5. Health Monitoring, Logs & Maintenance

- **Liveness**: `GET /health` → `{"status": "ok", "ai_mode": "live" | "demo"}`
- **Readiness (DB check)**: `GET /healthz` → `{"status": "ok", "database": "connected", ...}` (`503` if MySQL is unreachable)
- **Logs**: Application and Gunicorn access/error logs stream to `stdout`/`stderr` for Render/Railway log drains.
- **Updating Dependencies / Code**: Merge tested PRs into `production`, verify `/healthz` returns `200`, and run a backup before any manual SQL migration.

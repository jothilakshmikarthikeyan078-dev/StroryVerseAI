#!/bin/sh
set -e

mkdir -p "${UPLOAD_FOLDER:-/tmp/storyverse_data/uploads}" "${FAISS_INDEX_DIR:-/tmp/storyverse_data/faiss_indexes}" "${BACKUP_DIR:-/tmp/storyverse_data/backups}"

if [ "${AUTO_INIT_DB:-true}" = "true" ]; then
  echo "Ensuring MySQL schema exists (non-destructive)..."
  python -m backend.database.init_db || echo "Warning: DB schema check skipped; verify MYSQL_* connection."
  if [ "${AUTO_SEED_DEMO:-false}" = "true" ]; then
    echo "Checking initial sample seed data (skipped automatically if genres already exist)..."
    python -m backend.database.seed || echo "Warning: DB seed skipped."
  fi
fi

exec gunicorn -c gunicorn.conf.py app:app

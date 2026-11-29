"""StoryVerse AI — Automated MySQL Backup Script with Retention Pruning."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import gzip
import json
from pathlib import Path
from typing import Any

from backend.config import Config
from backend.database.connection import db_cursor

# Table export order respects foreign-key dependencies
BACKUP_TABLES = [
    "users",
    "genres",
    "stories",
    "chapters",
    "bookmarks",
    "reading_history",
    "reviews",
    "comments",
    "follows",
    "user_preferences",
    "reports",
]


def _json_default(obj: Any) -> str:
    if hasattr(obj, "isoformat"):
        return obj.isoformat()
    return str(obj)


def create_backup(output_dir: str | None = None, retention_days: int | None = None) -> Path:
    target_dir = Path(output_dir or Config.BACKUP_DIR)
    target_dir.mkdir(parents=True, exist_ok=True)
    keep_days = retention_days if retention_days is not None else Config.BACKUP_RETENTION_DAYS

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%SZ")
    out_path = target_dir / f"storyverse_backup_{timestamp}.json.gz"

    snapshot: dict[str, Any] = {
        "created_at_utc": timestamp,
        "database": Config.MYSQL_DB,
        "tables": {},
    }

    with db_cursor() as cur:
        cur.execute("SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        for table in BACKUP_TABLES:
            cur.execute(f"SELECT * FROM `{table}`")
            snapshot["tables"][table] = list(cur.fetchall())

    with gzip.open(out_path, "wt", encoding="utf-8") as gz:
        json.dump(snapshot, gz, ensure_ascii=False, default=_json_default)

    # Prune backups older than retention window
    cutoff = datetime.now(timezone.utc) - timedelta(days=max(1, keep_days))
    for old_file in target_dir.glob("storyverse_backup_*.json.gz"):
        mtime = datetime.fromtimestamp(old_file.stat().st_mtime, tz=timezone.utc)
        if mtime < cutoff and old_file != out_path:
            old_file.unlink(missing_ok=True)

    return out_path


if __name__ == "__main__":
    archive = create_backup()
    print(f"Backup written to {archive}")

"""StoryVerse AI — Safe Database Restore Utility (supports --dry-run and --confirm)."""
from __future__ import annotations

import argparse
import gzip
import json
from pathlib import Path
from typing import Any

from backend.database.connection import db_cursor
from backend.database.init_db import init_database
from scripts.backup_db import BACKUP_TABLES


def inspect_backup(archive_path: Path) -> dict[str, Any]:
    with gzip.open(archive_path, "rt", encoding="utf-8") as gz:
        data = json.load(gz)
    counts = {tbl: len(data.get("tables", {}).get(tbl, [])) for tbl in BACKUP_TABLES}
    return {
        "created_at_utc": data.get("created_at_utc"),
        "database": data.get("database"),
        "counts": counts,
        "data": data,
    }


def restore_backup(archive_path: Path, confirm: bool = False) -> dict[str, int]:
    info = inspect_backup(archive_path)
    if not confirm:
        return info["counts"]

    init_database()
    tables_data = info["data"].get("tables", {})

    with db_cursor(commit=True) as cur:
        cur.execute("SET FOREIGN_KEY_CHECKS = 0")
        try:
            for table in reversed(BACKUP_TABLES):
                cur.execute(f"DELETE FROM `{table}`")

            for table in BACKUP_TABLES:
                rows = tables_data.get(table, [])
                if not rows:
                    continue
                cols = list(rows[0].keys())
                col_sql = ", ".join(f"`{c}`" for c in cols)
                placeholders = ", ".join(["%s"] * len(cols))
                sql = f"INSERT INTO `{table}` ({col_sql}) VALUES ({placeholders})"
                for row in rows:
                    cur.execute(sql, tuple(row.get(c) for c in cols))
        finally:
            cur.execute("SET FOREIGN_KEY_CHECKS = 1")

    return info["counts"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Inspect or restore a StoryVerse AI MySQL backup.")
    parser.add_argument("archive", type=Path, help="Path to storyverse_backup_*.json.gz")
    parser.add_argument("--confirm", action="store_true", help="Actually overwrite DB tables with backup contents")
    args = parser.parse_args()

    result = restore_backup(args.archive, confirm=args.confirm)
    mode = "RESTORED" if args.confirm else "DRY-RUN"
    print(f"[{mode}] Row counts: {result}")

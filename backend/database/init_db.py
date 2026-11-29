"""StoryVerse AI — Safe MySQL Schema Initialization (supports Managed Cloud MySQL)."""
from __future__ import annotations

from pathlib import Path
from pymysql.err import MySQLError

from backend.config import Config
from backend.database.connection import get_connection


def _execute_schema_statements(cur, raw_sql: str) -> None:
    statements = [s.strip() for s in raw_sql.split(";") if s.strip()]
    for stmt in statements:
        lines = [ln for ln in stmt.splitlines() if not ln.strip().startswith("--")]
        cleaned = "\n".join(lines).strip()
        if not cleaned:
            continue
        upper = cleaned.upper()
        if upper.startswith("CREATE DATABASE") or upper.startswith("USE "):
            continue
        cur.execute(cleaned)


def init_database() -> None:
    """Create database if permitted, then create all tables idempotently."""
    schema_path = Path(__file__).resolve().parent / "schema.sql"
    raw_sql = schema_path.read_text(encoding="utf-8")

    # Try creating database when user has server-level privileges; fall back to pre-created DB
    try:
        conn = get_connection(include_db=False)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    f"CREATE DATABASE IF NOT EXISTS `{Config.MYSQL_DB}` "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
            conn.commit()
        finally:
            conn.close()
    except MySQLError:
        pass

    conn = get_connection(include_db=True)
    try:
        with conn.cursor() as cur:
            _execute_schema_statements(cur, raw_sql)
        conn.commit()
    finally:
        conn.close()


if __name__ == "__main__":
    init_database()
    print(f"Initialized database '{Config.MYSQL_DB}' successfully.")

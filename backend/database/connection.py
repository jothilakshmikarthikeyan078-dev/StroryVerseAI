"""StoryVerse AI — Resilient MySQL Connection & Query Helpers."""
from __future__ import annotations

from contextlib import contextmanager
import time
from typing import Any, Generator
import pymysql
from pymysql.cursors import DictCursor
from pymysql.err import OperationalError

from backend.config import Config

TRANSIENT_MYSQL_CODES = {2003, 2006, 2013}


def get_connection(include_db: bool = True) -> pymysql.connections.Connection:
    """Create a PyMySQL connection using environment-configured credentials and optional TLS."""
    kwargs: dict[str, Any] = {
        "host": Config.MYSQL_HOST,
        "port": Config.MYSQL_PORT,
        "user": Config.MYSQL_USER,
        "password": Config.MYSQL_PASSWORD,
        "charset": "utf8mb4",
        "cursorclass": DictCursor,
        "autocommit": False,
        "connect_timeout": 10,
        "read_timeout": 30,
        "write_timeout": 30,
    }
    if include_db:
        kwargs["database"] = Config.MYSQL_DB
    if Config.MYSQL_SSL_CA:
        kwargs["ssl"] = {"ca": Config.MYSQL_SSL_CA}
    elif Config.MYSQL_SSL:
        import os
        linux_ca = "/etc/ssl/certs/ca-certificates.crt"
        if os.path.exists(linux_ca):
            kwargs["ssl"] = {"ca": linux_ca}
        else:
            try:
                import certifi

                kwargs["ssl"] = {"ca": certifi.where()}
            except Exception:
                kwargs["ssl"] = {"check_hostname": False}
    return pymysql.connect(**kwargs)


@contextmanager
def db_cursor(commit: bool = False) -> Generator[DictCursor, None, None]:
    """Yield a managed DictCursor with transient-disconnect retry, commit/rollback, and close."""
    last_err: Exception | None = None
    conn = None
    for attempt in range(2):
        try:
            conn = get_connection(include_db=True)
            break
        except OperationalError as exc:
            last_err = exc
            if exc.args and exc.args[0] in TRANSIENT_MYSQL_CODES and attempt == 0:
                time.sleep(0.25)
                continue
            raise
    if conn is None:
        raise last_err or RuntimeError("Unable to connect to MySQL.")

    try:
        with conn.cursor() as cur:
            yield cur
        if commit:
            conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def ping_database() -> bool:
    """Verify MySQL connectivity cleanly for readiness health checks."""
    with db_cursor() as cur:
        cur.execute("SELECT 1 AS ok")
        row = cur.fetchone()
        return bool(row and row.get("ok") == 1)


def fetch_all(sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    with db_cursor() as cur:
        cur.execute(sql, params)
        return list(cur.fetchall())


def fetch_one(sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
    with db_cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchone()


def execute_write(sql: str, params: tuple[Any, ...] = ()) -> int:
    with db_cursor(commit=True) as cur:
        cur.execute(sql, params)
        return cur.lastrowid or cur.rowcount

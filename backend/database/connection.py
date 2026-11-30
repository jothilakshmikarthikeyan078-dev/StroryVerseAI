"""StoryVerse AI — Resilient MySQL Connection & Query Helpers."""
from __future__ import annotations

from contextlib import contextmanager
import os
import ssl
import tempfile
import time
from typing import Any, Generator
import pymysql
from pymysql.cursors import DictCursor
from pymysql.err import OperationalError

from backend.config import Config

TRANSIENT_MYSQL_CODES = {2003, 2006, 2013}
_CACHED_PEM_PATH: str | None = None


def _resolve_ssl_context() -> ssl.SSLContext | None:
    """Build a verified TLS context for managed MySQL/MariaDB (e.g. Layerbase SSL=REQUIRED)."""
    global _CACHED_PEM_PATH
    ca_path: str | None = None

    if Config.MYSQL_SSL_CA:
        ca_path = Config.MYSQL_SSL_CA
    elif Config.MYSQL_SSL_CA_PEM:
        if _CACHED_PEM_PATH is None or not os.path.exists(_CACHED_PEM_PATH):
            pem_text = Config.MYSQL_SSL_CA_PEM.replace("\\n", "\n")
            tmp = tempfile.NamedTemporaryFile(mode="w", suffix=".pem", encoding="utf-8", delete=False)
            tmp.write(pem_text)
            tmp.flush()
            tmp.close()
            _CACHED_PEM_PATH = tmp.name
        ca_path = _CACHED_PEM_PATH
    elif Config.MYSQL_SSL:
        linux_ca = "/etc/ssl/certs/ca-certificates.crt"
        if os.path.exists(linux_ca):
            ca_path = linux_ca
        else:
            try:
                import certifi

                ca_path = certifi.where()
            except Exception:
                ca_path = None

    if ca_path is None and not Config.MYSQL_SSL:
        return None

    ctx = ssl.create_default_context(cafile=ca_path)
    ctx.check_hostname = True
    ctx.verify_mode = ssl.CERT_REQUIRED
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    return ctx


def get_connection(include_db: bool = True) -> pymysql.connections.Connection:
    """Create a PyMySQL connection using environment-configured credentials and verified TLS."""
    kwargs: dict[str, Any] = {
        "host": Config.MYSQL_HOST,
        "port": Config.MYSQL_PORT,
        "user": Config.MYSQL_USER,
        "password": Config.MYSQL_PASSWORD,
        "charset": "utf8mb4",
        "cursorclass": DictCursor,
        "autocommit": False,
        "connect_timeout": max(5, Config.MYSQL_CONNECT_TIMEOUT),
        "read_timeout": 30,
        "write_timeout": 30,
    }
    if include_db:
        kwargs["database"] = Config.MYSQL_DB
    ssl_ctx = _resolve_ssl_context()
    if ssl_ctx is not None:
        kwargs["ssl"] = ssl_ctx
    return pymysql.connect(**kwargs)


@contextmanager
def db_cursor(commit: bool = False) -> Generator[DictCursor, None, None]:
    """Yield a managed DictCursor with transient-disconnect/wake-up retry, commit/rollback, and close."""
    last_err: Exception | None = None
    conn = None
    backoff = (0.5, 1.5)
    for attempt in range(3):
        try:
            conn = get_connection(include_db=True)
            break
        except OperationalError as exc:
            last_err = exc
            if exc.args and exc.args[0] in TRANSIENT_MYSQL_CODES and attempt < len(backoff):
                time.sleep(backoff[attempt])
                continue
            raise
    if conn is None:
        raise last_err or RuntimeError("Unable to connect to MySQL/MariaDB.")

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

"""StoryVerse AI — Application configuration loaded strictly from environment variables."""
from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _parse_mysql_url(raw_url: str) -> dict[str, str | int | bool | None]:
    parsed = urlparse(raw_url)
    query = {k.lower(): v[-1].strip().lower() for k, v in parse_qs(parsed.query).items() if v}
    ssl_flag: bool | None = None
    ssl_mode = query.get("ssl-mode") or query.get("ssl_mode") or query.get("sslmode") or ""
    if ssl_mode in {"required", "require", "verify_ca", "verify-ca", "verify_identity", "verify-full", "true", "1"}:
        ssl_flag = True
    elif ssl_mode in {"disabled", "disable", "false", "0"}:
        ssl_flag = False
    elif "ssl" in query:
        ssl_flag = query["ssl"] in {"true", "1", "yes", "required"}

    return {
        "host": parsed.hostname or "127.0.0.1",
        "port": parsed.port or 3306,
        "user": unquote(parsed.username or "root"),
        "password": unquote(parsed.password or ""),
        "db": (parsed.path or "/storyverse_ai").lstrip("/") or "storyverse_ai",
        "ssl": ssl_flag,
    }


_URL_CFG = _parse_mysql_url(
    os.getenv("DATABASE_URL", "").strip() or os.getenv("MYSQL_URL", "").strip()
) if (os.getenv("DATABASE_URL") or os.getenv("MYSQL_URL")) else {}


class Config:
    """Central runtime configuration for Flask, MySQL, FAISS, backups, uploads, and Gemini AI."""

    SECRET_KEY: str = os.getenv("FLASK_SECRET_KEY") or os.urandom(32).hex()
    HAS_EXPLICIT_SECRET: bool = bool(os.getenv("FLASK_SECRET_KEY", "").strip())
    DEBUG: bool = os.getenv("FLASK_DEBUG", "false").lower() == "true"
    PUBLIC_BASE_URL: str = os.getenv("PUBLIC_BASE_URL", "").strip()

    MYSQL_HOST: str = (
        str(_URL_CFG.get("host"))
        if _URL_CFG
        else (os.getenv("MYSQL_HOST") or os.getenv("MYSQLHOST") or "127.0.0.1")
    )
    MYSQL_PORT: int = int(
        _URL_CFG.get("port")
        if _URL_CFG
        else (os.getenv("MYSQL_PORT") or os.getenv("MYSQLPORT") or "3306")
    )
    MYSQL_USER: str = (
        str(_URL_CFG.get("user"))
        if _URL_CFG
        else (os.getenv("MYSQL_USER") or os.getenv("MYSQLUSER") or "root")
    )
    MYSQL_PASSWORD: str = (
        str(_URL_CFG.get("password"))
        if _URL_CFG
        else (os.getenv("MYSQL_PASSWORD") or os.getenv("MYSQLPASSWORD") or "")
    )
    MYSQL_DB: str = (
        str(_URL_CFG.get("db"))
        if _URL_CFG
        else (os.getenv("MYSQL_DB") or os.getenv("MYSQLDATABASE") or "storyverse_ai")
    )
    _ENV_MYSQL_SSL: str = os.getenv("MYSQL_SSL", "").strip().lower()
    MYSQL_SSL: bool = (
        (_ENV_MYSQL_SSL == "true")
        if _ENV_MYSQL_SSL
        else bool(_URL_CFG.get("ssl")) if _URL_CFG.get("ssl") is not None else False
    )
    MYSQL_SSL_CA: str = os.getenv("MYSQL_SSL_CA", "").strip()
    MYSQL_SSL_CA_PEM: str = os.getenv("MYSQL_SSL_CA_PEM", "").strip()
    MYSQL_CONNECT_TIMEOUT: int = int(os.getenv("MYSQL_CONNECT_TIMEOUT", "15"))

    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
    ENABLE_SENTENCE_TRANSFORMERS: bool = os.getenv("ENABLE_SENTENCE_TRANSFORMERS", "true").lower() == "true"
    HF_LOCAL_FILES_ONLY: bool = os.getenv("HF_LOCAL_FILES_ONLY", "false").lower() == "true"
    TORCH_NUM_THREADS: int = int(os.getenv("TORCH_NUM_THREADS", "1"))
    MAX_CACHED_STORY_INDEXES: int = int(os.getenv("MAX_CACHED_STORY_INDEXES", "3"))

    AI_RATE_LIMIT_PER_MIN: int = int(os.getenv("AI_RATE_LIMIT_PER_MIN", "25"))
    UPLOAD_FOLDER: str = os.getenv("UPLOAD_FOLDER", "").strip() or str(BASE_DIR / "uploads")
    FAISS_INDEX_DIR: str = os.getenv("FAISS_INDEX_DIR", "").strip() or str(BASE_DIR / "data" / "faiss_indexes")
    BACKUP_DIR: str = os.getenv("BACKUP_DIR", "").strip() or str(BASE_DIR / "data" / "backups")
    BACKUP_RETENTION_DAYS: int = int(os.getenv("BACKUP_RETENTION_DAYS", "14"))
    AUTO_SEED_DEMO: bool = os.getenv("AUTO_SEED_DEMO", "true").lower() == "true"
    MAX_CONTENT_LENGTH: int = 5 * 1024 * 1024  # 5 MB upload cap

    SESSION_COOKIE_HTTPONLY: bool = True
    SESSION_COOKIE_SAMESITE: str = "Lax"
    SESSION_COOKIE_SECURE: bool = os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true"

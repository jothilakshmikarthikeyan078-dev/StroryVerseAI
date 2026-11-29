"""Database models for users, preferences, follows, and RBAC."""
from __future__ import annotations

from typing import Any
import bcrypt

from backend.database.connection import execute_write, fetch_all, fetch_one


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    if not password or not password_hash:
        return False
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))


def create_user(
    username: str,
    email: str,
    password: str,
    role: str = "reader",
    bio: str = "",
    preferred_language: str = "English",
    favorite_genres: list[str] | None = None,
) -> int:
    pw_hash = hash_password(password)
    user_id = execute_write(
        "INSERT INTO users (username, email, password_hash, role, bio) VALUES (%s, %s, %s, %s, %s)",
        (username, email, pw_hash, role, bio),
    )
    genres_str = ",".join(favorite_genres or [])
    execute_write(
        "INSERT INTO user_preferences (user_id, preferred_language, favorite_genres) VALUES (%s, %s, %s)",
        (user_id, preferred_language, genres_str),
    )
    return user_id


def get_user_by_id(user_id: int) -> dict[str, Any] | None:
    return fetch_one(
        "SELECT id, username, email, role, bio, avatar_url, created_at FROM users WHERE id = %s",
        (user_id,),
    )


def get_user_for_login(identifier: str) -> dict[str, Any] | None:
    ident = (identifier or "").strip()
    return fetch_one(
        "SELECT id, username, email, password_hash, role, bio FROM users WHERE email = %s OR username = %s",
        (ident.lower(), ident),
    )


def get_user_preferences(user_id: int) -> dict[str, Any]:
    row = fetch_one(
        "SELECT user_id, preferred_language, favorite_genres, reading_theme FROM user_preferences WHERE user_id = %s",
        (user_id,),
    )
    if not row:
        return {
            "user_id": user_id,
            "preferred_language": "English",
            "favorite_genres": "",
            "favorite_genres_list": [],
            "reading_theme": "light",
        }
    genres_list = [g.strip() for g in (row.get("favorite_genres") or "").split(",") if g.strip()]
    row["favorite_genres_list"] = genres_list
    return row


def update_user_preferences(
    user_id: int,
    preferred_language: str,
    favorite_genres: list[str],
    bio: str | None = None,
) -> None:
    genres_str = ",".join([g.strip() for g in favorite_genres if g.strip()])
    execute_write(
        """
        INSERT INTO user_preferences (user_id, preferred_language, favorite_genres)
        VALUES (%s, %s, %s)
        ON DUPLICATE KEY UPDATE preferred_language = VALUES(preferred_language),
                                favorite_genres = VALUES(favorite_genres)
        """,
        (user_id, preferred_language, genres_str),
    )
    if bio is not None:
        execute_write("UPDATE users SET bio = %s WHERE id = %s", (bio.strip()[:500], user_id))


def list_all_users() -> list[dict[str, Any]]:
    return fetch_all(
        "SELECT id, username, email, role, bio, created_at FROM users ORDER BY created_at DESC"
    )


def list_popular_authors(limit: int = 6) -> list[dict[str, Any]]:
    return fetch_all(
        """
        SELECT u.id, u.username, u.bio,
               COUNT(s.id) AS story_count,
               COALESCE(SUM(s.views), 0) AS total_views
        FROM users u
        JOIN stories s ON s.author_id = u.id AND s.status = 'published'
        GROUP BY u.id, u.username, u.bio
        ORDER BY total_views DESC, story_count DESC
        LIMIT %s
        """,
        (limit,),
    )

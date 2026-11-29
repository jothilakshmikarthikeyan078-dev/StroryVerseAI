"""Database models for genres, stories, and chapters."""
from __future__ import annotations

from typing import Any
from backend.database.connection import execute_write, fetch_all, fetch_one


STORY_SELECT = """
SELECT s.id, s.author_id, u.username AS author_name, u.bio AS author_bio,
       s.genre_id, g.name AS genre_name, g.theme_key AS genre_theme_key,
       s.title, s.description, s.language, s.cover_image, s.status, s.views,
       s.created_at, s.updated_at,
       COALESCE(AVG(r.rating), 0) AS avg_rating,
       COUNT(DISTINCT r.id) AS review_count,
       COUNT(DISTINCT c.id) AS chapter_count
FROM stories s
JOIN users u ON u.id = s.author_id
JOIN genres g ON g.id = s.genre_id
LEFT JOIN reviews r ON r.story_id = s.id
LEFT JOIN chapters c ON c.story_id = s.id
"""

STORY_GROUP_BY = """
s.id, s.author_id, u.username, u.bio,
s.genre_id, g.name, g.theme_key,
s.title, s.description, s.language, s.cover_image, s.status, s.views,
s.created_at, s.updated_at
"""


def list_genres() -> list[dict[str, Any]]:
    return fetch_all("SELECT id, name, theme_key, description FROM genres ORDER BY name ASC")


def create_genre(name: str, theme_key: str, description: str = "") -> int:
    return execute_write(
        "INSERT INTO genres (name, theme_key, description) VALUES (%s, %s, %s)",
        (name, theme_key.lower(), description),
    )


def search_stories(
    query: str = "",
    genre: str = "",
    language: str = "",
    author: str = "",
    sort: str = "trending",
    limit: int = 24,
    include_drafts: bool = False,
) -> list[dict[str, Any]]:
    conditions = []
    params: list[Any] = []
    if not include_drafts:
        conditions.append("s.status = 'published'")
    if query:
        like = f"%{query.strip()}%"
        conditions.append("(s.title LIKE %s OR s.description LIKE %s OR u.username LIKE %s OR g.name LIKE %s)")
        params.extend([like, like, like, like])
    if genre:
        conditions.append("LOWER(g.name) = LOWER(%s)")
        params.append(genre.strip())
    if language:
        conditions.append("LOWER(s.language) = LOWER(%s)")
        params.append(language.strip())
    if author:
        conditions.append("u.username LIKE %s")
        params.append(f"%{author.strip()}%")

    where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    order_map = {
        "latest": "s.created_at DESC",
        "rating": "avg_rating DESC, s.views DESC",
        "trending": "s.views DESC, avg_rating DESC",
    }
    order_sql = order_map.get(sort, "s.views DESC, s.created_at DESC")

    sql = f"""
    {STORY_SELECT}
    {where_sql}
    GROUP BY {STORY_GROUP_BY}
    ORDER BY {order_sql}
    LIMIT %s
    """
    params.append(limit)
    return fetch_all(sql, tuple(params))


def get_story_by_id(story_id: int) -> dict[str, Any] | None:
    sql = f"""
    {STORY_SELECT}
    WHERE s.id = %s
    GROUP BY {STORY_GROUP_BY}
    """
    return fetch_one(sql, (story_id,))


def list_stories_by_author(author_id: int, published_only: bool = False) -> list[dict[str, Any]]:
    status_clause = "AND s.status = 'published'" if published_only else ""
    sql = f"""
    {STORY_SELECT}
    WHERE s.author_id = %s {status_clause}
    GROUP BY {STORY_GROUP_BY}
    ORDER BY s.updated_at DESC
    """
    return fetch_all(sql, (author_id,))


def create_story(
    author_id: int,
    genre_id: int,
    title: str,
    description: str,
    language: str,
    cover_image: str,
    status: str = "draft",
) -> int:
    return execute_write(
        """
        INSERT INTO stories (author_id, genre_id, title, description, language, cover_image, status)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        """,
        (author_id, genre_id, title, description, language, cover_image, status),
    )


def update_story(
    story_id: int,
    title: str,
    description: str,
    genre_id: int,
    language: str,
    cover_image: str | None = None,
) -> None:
    if cover_image:
        execute_write(
            """
            UPDATE stories SET title=%s, description=%s, genre_id=%s, language=%s, cover_image=%s
            WHERE id=%s
            """,
            (title, description, genre_id, language, cover_image, story_id),
        )
    else:
        execute_write(
            "UPDATE stories SET title=%s, description=%s, genre_id=%s, language=%s WHERE id=%s",
            (title, description, genre_id, language, story_id),
        )


def publish_story(story_id: int) -> None:
    execute_write("UPDATE stories SET status = 'published' WHERE id = %s", (story_id,))


def delete_story(story_id: int) -> None:
    execute_write("DELETE FROM stories WHERE id = %s", (story_id,))


def increment_story_views(story_id: int) -> None:
    execute_write("UPDATE stories SET views = views + 1 WHERE id = %s", (story_id,))


def list_chapters(story_id: int) -> list[dict[str, Any]]:
    return fetch_all(
        """
        SELECT id, story_id, chapter_number, title, content, word_count, created_at
        FROM chapters
        WHERE story_id = %s
        ORDER BY chapter_number ASC
        """,
        (story_id,),
    )


def get_chapter(story_id: int, chapter_id: int) -> dict[str, Any] | None:
    return fetch_one(
        """
        SELECT id, story_id, chapter_number, title, content, word_count, created_at
        FROM chapters
        WHERE story_id = %s AND id = %s
        """,
        (story_id, chapter_id),
    )


def get_chapter_by_number(story_id: int, chapter_number: int) -> dict[str, Any] | None:
    return fetch_one(
        """
        SELECT id, story_id, chapter_number, title, content, word_count, created_at
        FROM chapters
        WHERE story_id = %s AND chapter_number = %s
        """,
        (story_id, chapter_number),
    )


def add_chapter(story_id: int, title: str, content: str) -> int:
    row = fetch_one(
        "SELECT COALESCE(MAX(chapter_number), 0) AS max_num FROM chapters WHERE story_id = %s",
        (story_id,),
    )
    next_num = int((row or {}).get("max_num", 0)) + 1
    words = len(content.split())
    return execute_write(
        """
        INSERT INTO chapters (story_id, chapter_number, title, content, word_count)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (story_id, next_num, title, content, words),
    )

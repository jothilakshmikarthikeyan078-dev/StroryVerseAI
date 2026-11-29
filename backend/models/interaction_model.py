"""Database models for bookmarks, reading history, reviews, comments, follows, and reports."""
from __future__ import annotations

from typing import Any
from backend.database.connection import execute_write, fetch_all, fetch_one
from backend.models.story_model import STORY_GROUP_BY, STORY_SELECT


def toggle_bookmark(user_id: int, story_id: int, chapter_id: int | None = None) -> bool:
    if chapter_id is None:
        existing = fetch_one(
            "SELECT id FROM bookmarks WHERE user_id=%s AND story_id=%s AND chapter_id IS NULL",
            (user_id, story_id),
        )
        if existing:
            execute_write("DELETE FROM bookmarks WHERE id=%s", (existing["id"],))
            return False
        execute_write(
            "INSERT INTO bookmarks (user_id, story_id, chapter_id) VALUES (%s, %s, NULL)",
            (user_id, story_id),
        )
        return True

    existing = fetch_one(
        "SELECT id FROM bookmarks WHERE user_id=%s AND story_id=%s AND chapter_id=%s",
        (user_id, story_id, chapter_id),
    )
    if existing:
        execute_write("DELETE FROM bookmarks WHERE id=%s", (existing["id"],))
        return False
    execute_write(
        "INSERT INTO bookmarks (user_id, story_id, chapter_id) VALUES (%s, %s, %s)",
        (user_id, story_id, chapter_id),
    )
    return True


def is_bookmarked(user_id: int, story_id: int, chapter_id: int | None = None) -> bool:
    if chapter_id is None:
        row = fetch_one(
            "SELECT id FROM bookmarks WHERE user_id=%s AND story_id=%s AND chapter_id IS NULL",
            (user_id, story_id),
        )
    else:
        row = fetch_one(
            "SELECT id FROM bookmarks WHERE user_id=%s AND story_id=%s AND chapter_id=%s",
            (user_id, story_id, chapter_id),
        )
    return row is not None


def list_user_bookmarked_stories(user_id: int) -> list[dict[str, Any]]:
    sql = f"""
    {STORY_SELECT}
    JOIN bookmarks b ON b.story_id = s.id AND b.user_id = %s
    WHERE s.status = 'published'
    GROUP BY {STORY_GROUP_BY}
    ORDER BY MAX(b.created_at) DESC
    """
    return fetch_all(sql, (user_id,))


def list_user_favorite_stories(user_id: int) -> list[dict[str, Any]]:
    sql = f"""
    {STORY_SELECT}
    JOIN reviews rv ON rv.story_id = s.id AND rv.user_id = %s AND rv.rating >= 4
    WHERE s.status = 'published'
    GROUP BY {STORY_GROUP_BY}
    ORDER BY MAX(rv.rating) DESC, MAX(rv.created_at) DESC
    """
    return fetch_all(sql, (user_id,))


def upsert_reading_history(user_id: int, story_id: int, chapter_id: int, progress_percent: int) -> None:
    pct = max(0, min(100, int(progress_percent)))
    execute_write(
        """
        INSERT INTO reading_history (user_id, story_id, chapter_id, progress_percent)
        VALUES (%s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE chapter_id = VALUES(chapter_id),
                                progress_percent = VALUES(progress_percent)
        """,
        (user_id, story_id, chapter_id, pct),
    )


def get_reading_history(user_id: int, limit: int = 12) -> list[dict[str, Any]]:
    return fetch_all(
        """
        SELECT rh.story_id, rh.chapter_id, rh.progress_percent, rh.last_read_at,
               s.title AS story_title, s.cover_image, g.name AS genre_name,
               c.chapter_number, c.title AS chapter_title
        FROM reading_history rh
        JOIN stories s ON s.id = rh.story_id
        JOIN genres g ON g.id = s.genre_id
        JOIN chapters c ON c.id = rh.chapter_id
        WHERE rh.user_id = %s AND s.status = 'published'
        ORDER BY rh.last_read_at DESC
        LIMIT %s
        """,
        (user_id, limit),
    )


def upsert_review(user_id: int, story_id: int, rating: int, comment: str) -> None:
    safe_rating = max(1, min(5, int(rating)))
    execute_write(
        """
        INSERT INTO reviews (user_id, story_id, rating, comment)
        VALUES (%s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE rating = VALUES(rating), comment = VALUES(comment)
        """,
        (user_id, story_id, safe_rating, comment),
    )


def list_story_reviews(story_id: int) -> list[dict[str, Any]]:
    return fetch_all(
        """
        SELECT r.id, r.rating, r.comment, r.created_at, u.username
        FROM reviews r
        JOIN users u ON u.id = r.user_id
        WHERE r.story_id = %s
        ORDER BY r.created_at DESC
        """,
        (story_id,),
    )


def add_comment(user_id: int, chapter_id: int, content: str) -> int:
    return execute_write(
        "INSERT INTO comments (user_id, chapter_id, content) VALUES (%s, %s, %s)",
        (user_id, chapter_id, content),
    )


def list_chapter_comments(chapter_id: int) -> list[dict[str, Any]]:
    return fetch_all(
        """
        SELECT cm.id, cm.content, cm.created_at, u.username
        FROM comments cm
        JOIN users u ON u.id = cm.user_id
        WHERE cm.chapter_id = %s
        ORDER BY cm.created_at DESC
        """,
        (chapter_id,),
    )


def toggle_follow(follower_id: int, author_id: int) -> bool:
    existing = fetch_one(
        "SELECT id FROM follows WHERE follower_id=%s AND author_id=%s",
        (follower_id, author_id),
    )
    if existing:
        execute_write("DELETE FROM follows WHERE id=%s", (existing["id"],))
        return False
    execute_write(
        "INSERT INTO follows (follower_id, author_id) VALUES (%s, %s)",
        (follower_id, author_id),
    )
    return True


def is_following(follower_id: int, author_id: int) -> bool:
    return (
        fetch_one(
            "SELECT id FROM follows WHERE follower_id=%s AND author_id=%s",
            (follower_id, author_id),
        )
        is not None
    )


def list_followed_authors(follower_id: int) -> list[dict[str, Any]]:
    return fetch_all(
        """
        SELECT u.id, u.username, u.bio
        FROM follows f
        JOIN users u ON u.id = f.author_id
        WHERE f.follower_id = %s
        ORDER BY f.created_at DESC
        """,
        (follower_id,),
    )


def create_report(story_id: int, reporter_id: int, reason: str) -> int:
    return execute_write(
        "INSERT INTO reports (story_id, reporter_id, reason) VALUES (%s, %s, %s)",
        (story_id, reporter_id, reason),
    )


def list_reports() -> list[dict[str, Any]]:
    return fetch_all(
        """
        SELECT rp.id, rp.story_id, rp.reason, rp.status, rp.created_at,
               s.title AS story_title, u.username AS reporter_name
        FROM reports rp
        JOIN stories s ON s.id = rp.story_id
        JOIN users u ON u.id = rp.reporter_id
        ORDER BY rp.created_at DESC
        """
    )


def update_report_status(report_id: int, status: str) -> None:
    safe = status if status in {"pending", "resolved", "dismissed"} else "resolved"
    execute_write("UPDATE reports SET status=%s WHERE id=%s", (safe, report_id))

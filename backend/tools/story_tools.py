"""StoryVerse AI — Reusable Database-Backed Tools for AI Agents."""
from __future__ import annotations

import re
from typing import Any

from backend.models import interaction_model, story_model, user_model


def search_stories(
    query: str = "",
    genre: str = "",
    language: str = "",
    author: str = "",
    sort: str = "trending",
    limit: int = 8,
) -> list[dict[str, Any]]:
    """Search published stories in MySQL by title, description, author, genre, and language."""
    return story_model.search_stories(
        query=query,
        genre=genre,
        language=language,
        author=author,
        sort=sort,
        limit=limit,
    )


def get_story_details(story_id: int) -> dict[str, Any] | None:
    """Fetch complete story metadata, chapter directory, and review count from MySQL."""
    story = story_model.get_story_by_id(story_id)
    if not story:
        return None
    chapters = story_model.list_chapters(story_id)
    reviews = interaction_model.list_story_reviews(story_id)
    story["chapters"] = [
        {
            "id": ch["id"],
            "chapter_number": ch["chapter_number"],
            "title": ch["title"],
            "word_count": ch["word_count"],
        }
        for ch in chapters
    ]
    story["reviews"] = reviews[:5]
    return story


def get_chapter_content(
    story_id: int,
    chapter_id: int | None = None,
    chapter_number: int | None = None,
) -> dict[str, Any] | None:
    """Retrieve full text for a specific chapter (by chapter_id or chapter_number)."""
    if chapter_id is not None:
        return story_model.get_chapter(story_id, chapter_id)
    if chapter_number is not None:
        return story_model.get_chapter_by_number(story_id, chapter_number)
    chapters = story_model.list_chapters(story_id)
    return chapters[0] if chapters else None


def get_user_preferences(user_id: int | None) -> dict[str, Any]:
    """Fetch a user's preferred language and favourite genres."""
    if not user_id:
        return {
            "user_id": None,
            "preferred_language": "English",
            "favorite_genres": "",
            "favorite_genres_list": [],
            "reading_theme": "light",
        }
    return user_model.get_user_preferences(user_id)


def save_bookmark(user_id: int, story_id: int, chapter_id: int | None = None) -> dict[str, Any]:
    """Toggle/save a story or chapter bookmark in MySQL."""
    bookmarked = interaction_model.toggle_bookmark(user_id, story_id, chapter_id)
    return {"user_id": user_id, "story_id": story_id, "chapter_id": chapter_id, "bookmarked": bookmarked}


def get_reading_history(user_id: int | None, limit: int = 8) -> list[dict[str, Any]]:
    """Fetch user reading progress records from MySQL."""
    if not user_id:
        return []
    return interaction_model.get_reading_history(user_id, limit=limit)


def generate_story_summary(story_id: int, chapter_id: int | None = None) -> dict[str, Any]:
    """Assemble grounded story/chapter text from MySQL for summarization."""
    story = story_model.get_story_by_id(story_id)
    if not story:
        return {"found": False, "summary": "Story not found."}
    if chapter_id:
        ch = story_model.get_chapter(story_id, chapter_id)
        if not ch:
            return {"found": False, "summary": "Requested chapter does not exist."}
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", ch["content"]) if s.strip()]
        extractive = " ".join(sentences[:3]) if sentences else ch["content"][:300]
        return {
            "found": True,
            "scope": "chapter",
            "story_title": story["title"],
            "chapter_number": ch["chapter_number"],
            "chapter_title": ch["title"],
            "extractive_summary": extractive,
            "raw_text": ch["content"],
        }

    chapters = story_model.list_chapters(story_id)
    excerpt = "\n\n".join(f"Chapter {c['chapter_number']} ({c['title']}): {c['content'][:450]}" for c in chapters[:4])
    return {
        "found": True,
        "scope": "story",
        "story_title": story["title"],
        "genre": story["genre_name"],
        "description": story["description"],
        "extractive_summary": story["description"],
        "raw_text": excerpt or story["description"],
    }


def recommend_stories(
    user_id: int | None = None,
    genre: str | None = None,
    story_id: int | None = None,
    limit: int = 6,
) -> list[dict[str, Any]]:
    """Score and rank stories from MySQL using preferences, reading history, genre, and popularity."""
    prefs = get_user_preferences(user_id)
    history = get_reading_history(user_id, limit=10)
    read_story_ids = {h["story_id"] for h in history}
    history_genres = {h["genre_name"].lower() for h in history if h.get("genre_name")}
    fav_genres = {g.lower() for g in prefs.get("favorite_genres_list", [])}
    pref_lang = (prefs.get("preferred_language") or "").lower()

    anchor_genre = (genre or "").strip().lower()
    if story_id and not anchor_genre:
        anchor = story_model.get_story_by_id(story_id)
        if anchor:
            anchor_genre = (anchor.get("genre_name") or "").lower()

    candidates = story_model.search_stories(sort="trending", limit=40)
    scored: list[dict[str, Any]] = []
    for item in candidates:
        if story_id and item["id"] == story_id:
            continue
        score = float(item.get("avg_rating") or 0) * 1.4 + min(3.0, float(item.get("views") or 0) / 800.0)
        reasons: list[str] = []
        g_low = (item.get("genre_name") or "").lower()
        l_low = (item.get("language") or "").lower()

        if anchor_genre and g_low == anchor_genre:
            score += 4.5
            reasons.append(f"matches {item['genre_name']} mood")
        if g_low in fav_genres:
            score += 3.5
            reasons.append(f"aligns with your favourite genre ({item['genre_name']})")
        if g_low in history_genres:
            score += 2.0
            reasons.append(f"similar to stories in your reading history")
        if pref_lang and l_low == pref_lang:
            score += 1.5
            reasons.append(f"in your preferred language ({item['language']})")
        if item["id"] in read_story_ids:
            score -= 0.5

        if not reasons:
            reasons.append(f"popular {item['genre_name']} story ({item['views']} reads)")

        enriched = dict(item)
        enriched["score"] = round(score, 2)
        enriched["reason"] = "Recommended because it " + " and ".join(reasons[:2]) + "."
        scored.append(enriched)

    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored[:limit]

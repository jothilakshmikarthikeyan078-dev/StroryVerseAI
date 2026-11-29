"""StoryVerse AI — Story Recommendation Agent."""
from __future__ import annotations

from typing import Any

from backend.models import interaction_model
from backend.services.gemini_client import gemini_client
from backend.tools import story_tools


KNOWN_GENRES = ["fantasy", "romance", "horror", "adventure", "mystery", "sci-fi"]


class StoryRecommendationAgent:
    """Recommends stories from MySQL using preferences, history, bookmarks, and novelty."""

    name = "StoryRecommendationAgent"

    def recommend(
        self,
        user_id: int | None = None,
        query_text: str = "",
        story_id: int | None = None,
        exclude_ids: list[int] | None = None,
        limit: int = 4,
    ) -> dict[str, Any]:
        tools_used = ["get_user_preferences", "get_reading_history", "recommend_stories"]
        detected_genre = None
        low_q = (query_text or "").lower()
        for g in KNOWN_GENRES:
            if g in low_q:
                detected_genre = g
                break

        excluded = set(int(x) for x in (exclude_ids or []) if x is not None)
        bookmarked_ids: set[int] = set()
        if user_id:
            try:
                bookmarked_ids = {
                    b["id"] for b in interaction_model.list_user_bookmarked_stories(user_id)
                }
            except Exception:
                bookmarked_ids = set()

        # Fetch a wider candidate pool so we can filter out recently recommended stories
        pool = story_tools.recommend_stories(
            user_id=user_id,
            genre=detected_genre,
            story_id=story_id,
            limit=max(limit * 4, 16),
        )

        # Boost stories sharing genre with user's saved bookmarks & filter excluded repeats
        fresh_pool: list[dict[str, Any]] = []
        fallback_pool: list[dict[str, Any]] = []
        for item in pool:
            enriched = dict(item)
            if item["id"] in bookmarked_ids:
                enriched["score"] = round(float(enriched.get("score", 0)) - 0.6, 2)
                enriched["reason"] = enriched.get("reason", "") + " (Already in your bookmarks.)"
            if item["id"] in excluded:
                fallback_pool.append(enriched)
            else:
                fresh_pool.append(enriched)

        recs = fresh_pool[:limit]
        if len(recs) < limit:
            needed = limit - len(recs)
            recs.extend(fallback_pool[:needed])

        if not recs and query_text:
            tools_used.append("search_stories")
            recs = story_tools.search_stories(query=query_text, limit=limit)

        if recs and gemini_client.is_live():
            bullet_context = "\n".join(
                f"- {r['title']} ({r['genre_name']}, {r['language']}): {r['description']} | Reason: {r.get('reason', '')}"
                for r in recs
            )
            gem = gemini_client.generate_text(
                system_prompt=(
                    "You are StoryVerse AI's Story Recommendation Agent. "
                    "Recommend ONLY the stories provided in the database list below and explain clearly why each fits the reader."
                ),
                user_prompt=f"Reader request: {query_text or 'Recommend stories for me'}\n\nDatabase matches:\n{bullet_context}",
            )
            if gem["mode"] == "live" and gem["text"]:
                return {
                    "agent": self.name,
                    "ai_mode": "live",
                    "reply": gem["text"],
                    "recommendations": recs,
                    "recommended_ids": [r["id"] for r in recs],
                    "tools_used": tools_used,
                }

        if not recs:
            reply = "No matching published stories were found in the database right now."
        else:
            lines = ["Here are personalized story recommendations from our library:"]
            for idx, r in enumerate(recs, 1):
                lines.append(
                    f"{idx}. {r['title']} by {r['author_name']} ({r['genre_name']} • {r['language']}) — {r.get('reason', r['description'])}"
                )
            if not gemini_client.is_live():
                lines.append("\n(Demo Mode: ranked directly from MySQL preferences, reading history, bookmarks, and ratings without a live Gemini API key.)")
            reply = "\n".join(lines)

        return {
            "agent": self.name,
            "ai_mode": "demo",
            "reply": reply,
            "recommendations": recs,
            "recommended_ids": [r["id"] for r in recs],
            "tools_used": tools_used,
        }


recommendation_agent = StoryRecommendationAgent()

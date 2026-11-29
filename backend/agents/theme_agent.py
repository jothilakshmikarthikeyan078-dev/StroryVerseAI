"""StoryVerse AI — Adaptive Theme Agent."""
from __future__ import annotations

from typing import Any
from backend.tools import story_tools


THEME_CONFIGS: dict[str, dict[str, Any]] = {
    "fantasy": {
        "theme_key": "fantasy",
        "theme_name": "Astral Fantasy",
        "mood": "Enchanted, celestial, wondrous",
        "primary": "#8b74f5",
        "secondary": "#4da6e8",
        "accent": "#f3c86b",
        "glow": "rgba(139, 116, 245, 0.28)",
        "hero_gradient": "linear-gradient(135deg, rgba(19, 17, 56, 0.92) 0%, rgba(56, 30, 105, 0.88) 50%, rgba(18, 49, 92, 0.9) 100%)",
        "particle_mode": "stars",
        "particle_color": "#fef0c7",
    },
    "romance": {
        "theme_key": "romance",
        "theme_name": "Rosewood Romance",
        "mood": "Warm, intimate, lyrical",
        "primary": "#d95f8d",
        "secondary": "#e5877e",
        "accent": "#f2a8c2",
        "glow": "rgba(217, 95, 141, 0.24)",
        "hero_gradient": "linear-gradient(135deg, rgba(44, 16, 42, 0.92) 0%, rgba(84, 28, 62, 0.88) 52%, rgba(46, 25, 68, 0.9) 100%)",
        "particle_mode": "petals",
        "particle_color": "#fbd5e5",
    },
    "horror": {
        "theme_key": "horror",
        "theme_name": "Obsidian Horror",
        "mood": "Eerie, misty, suspenseful",
        "primary": "#c94a4a",
        "secondary": "#6d2633",
        "accent": "#d98245",
        "glow": "rgba(201, 74, 74, 0.25)",
        "hero_gradient": "linear-gradient(135deg, rgba(10, 11, 20, 0.94) 0%, rgba(36, 15, 24, 0.92) 55%, rgba(18, 22, 38, 0.94) 100%)",
        "particle_mode": "fog",
        "particle_color": "#cbd5e1",
    },
    "adventure": {
        "theme_key": "adventure",
        "theme_name": "Emerald Horizon",
        "mood": "Vibrant, daring, untamed",
        "primary": "#2ca57e",
        "secondary": "#3b8cc4",
        "accent": "#e5a849",
        "glow": "rgba(44, 165, 126, 0.24)",
        "hero_gradient": "linear-gradient(135deg, rgba(10, 34, 40, 0.92) 0%, rgba(15, 68, 62, 0.88) 52%, rgba(18, 56, 88, 0.9) 100%)",
        "particle_mode": "leaves",
        "particle_color": "#c2f5e4",
    },
    "mystery": {
        "theme_key": "mystery",
        "theme_name": "Midnight Noir",
        "mood": "Atmospheric, investigative, sharp",
        "primary": "#4b7bec",
        "secondary": "#38a3c7",
        "accent": "#d9b25f",
        "glow": "rgba(75, 123, 236, 0.26)",
        "hero_gradient": "linear-gradient(135deg, rgba(9, 16, 40, 0.94) 0%, rgba(18, 36, 77, 0.9) 52%, rgba(19, 58, 86, 0.92) 100%)",
        "particle_mode": "clues",
        "particle_color": "#bfdbfe",
    },
    "sci-fi": {
        "theme_key": "sci-fi",
        "theme_name": "Celestial Sci-Fi",
        "mood": "Speculative, luminous, cosmic",
        "primary": "#3b9cc2",
        "secondary": "#6875e3",
        "accent": "#7dd3fc",
        "glow": "rgba(59, 156, 194, 0.25)",
        "hero_gradient": "linear-gradient(135deg, rgba(9, 20, 44, 0.92) 0%, rgba(18, 42, 79, 0.88) 52%, rgba(40, 38, 98, 0.9) 100%)",
        "particle_mode": "stars",
        "particle_color": "#bae6fd",
    },
}


class AdaptiveThemeAgent:
    """Selects a structured visual theme configuration based on genre and story mood."""

    name = "AdaptiveThemeAgent"

    def resolve_theme(
        self,
        story_id: int | None = None,
        genre: str | None = None,
    ) -> dict[str, Any]:
        tools_used: list[str] = []
        detected_genre = (genre or "").strip().lower()
        story_title = None

        if story_id:
            story = story_tools.get_story_details(story_id)
            tools_used.append("get_story_details")
            if story:
                story_title = story["title"]
                detected_genre = (story.get("genre_theme_key") or story.get("genre_name") or detected_genre).lower()

        if detected_genre not in THEME_CONFIGS:
            # Keyword mood fallback
            for key in THEME_CONFIGS:
                if key in detected_genre:
                    detected_genre = key
                    break

        theme = dict(THEME_CONFIGS.get(detected_genre, THEME_CONFIGS["fantasy"]))
        return {
            "agent": self.name,
            "story_id": story_id,
            "story_title": story_title,
            "theme": theme,
            "tools_used": tools_used,
        }


adaptive_theme_agent = AdaptiveThemeAgent()

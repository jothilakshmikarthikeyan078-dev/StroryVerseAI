"""StoryVerse AI — Story Analysis Agent."""
from __future__ import annotations

import re
from collections import Counter
from typing import Any

from backend.models import story_model
from backend.services.gemini_client import gemini_client
from backend.tools import story_tools


STOP_PROPER = {
    "The", "When", "High", "Unlike", "Inside", "Before", "After", "Beside", "Every",
    "Chapter", "Through", "Rain", "Dawn", "Station", "Guild", "Forbidden",
    "East", "West", "North", "South", "Cloud", "Bay", "Atlantic", "Chennai", "Lisbon",
    "Mylapore", "Pondicherry", "Munnar", "Earth", "Ceres", "Aethel", "Saltglass",
    "By", "At", "In", "On", "As", "For", "From", "Into", "With", "Until", "While",
}

THEME_KEYWORDS = {
    "Discovery & Wonder": ["star", "astrolabe", "chart", "signal", "horizon", "sanctuary", "library"],
    "Memory & Connection": ["letter", "memory", "voice", "echo", "poem", "lullaby", "marginalia"],
    "Mystery & Secrets": ["cipher", "lantern", "locked", "blueprint", "footprint", "secret", "ledger"],
    "Courage & Survival": ["storm", "monsoon", "ridge", "crossing", "cliff", "rescue", "tide"],
}

MOOD_MAP = {
    "Fantasy": "Enchanted, wondrous, and atmospheric",
    "Romance": "Warm, tender, and lyrical",
    "Horror": "Tense, uncanny, and suspenseful",
    "Adventure": "Energetic, daring, and scenic",
    "Mystery": "Intriguing, investigative, and shadowed",
    "Sci-Fi": "Speculative, luminous, and contemplative",
}


class StoryAnalysisAgent:
    """Analyzes published/draft stories strictly from source text without inventing events."""

    name = "StoryAnalysisAgent"

    @staticmethod
    def _first_sentences(text: str, count: int = 2) -> str:
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", (text or "").strip()) if s.strip()]
        return " ".join(sentences[:count]) if sentences else (text or "")[:240]

    @staticmethod
    def _extract_character_descriptions(corpus: str, names: list[str]) -> list[dict[str, str]]:
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", corpus) if s.strip()]
        descriptions: list[dict[str, str]] = []
        for name in names:
            mention = next((s for s in sentences if re.search(rf"\b{re.escape(name)}\b", s)), "")
            descriptions.append({
                "name": name,
                "context": mention[:200] if mention else "Appears in the story narrative.",
            })
        return descriptions

    def analyze(self, story_id: int) -> dict[str, Any]:
        tools_used = ["get_story_details", "generate_story_summary"]
        story = story_tools.get_story_details(story_id)
        if not story:
            return {
                "agent": self.name,
                "ai_mode": "demo",
                "analysis": None,
                "error": "Story not found in database.",
                "tools_used": tools_used,
            }

        chapters = story_model.list_chapters(story_id)
        summary_bundle = story_tools.generate_story_summary(story_id)
        chapter_texts = "\n\n".join(
            f"Chapter {c['chapter_number']} ({c['title']}): {c['content']}" for c in chapters
        )
        corpus = f"{story['title']}\n{story['description']}\n{chapter_texts}"

        chapter_summaries = [
            {
                "chapter_number": c["chapter_number"],
                "title": c["title"],
                "summary": self._first_sentences(c["content"], 2),
            }
            for c in chapters
        ]

        if gemini_client.is_live():
            gem = gemini_client.generate_json(
                system_prompt=(
                    "You are StoryVerse AI's Story Analysis Agent. Analyze ONLY the supplied story text. "
                    "Never invent characters or events not present in the source. "
                    "Return JSON with keys: summary (string), plot (string), characters (array of strings), "
                    "character_descriptions (array of {name, context}), key_events (array of strings), "
                    "genre (string), mood (string), themes (array of strings)."
                ),
                user_prompt=f"Genre: {story['genre_name']}\nTitle: {story['title']}\n\n{corpus[:7000]}",
            )
            if gem["mode"] == "live" and isinstance(gem["data"], dict):
                data = gem["data"]
                data.setdefault("chapter_summaries", chapter_summaries)
                return {
                    "agent": self.name,
                    "ai_mode": "live",
                    "analysis": data,
                    "tools_used": tools_used,
                }

        candidates = re.findall(r"\b([A-Z][a-z]{2,18})\b", corpus)
        counts = Counter(w for w in candidates if w not in STOP_PROPER)
        characters = [name for name, _ in counts.most_common(5)]
        char_descriptions = self._extract_character_descriptions(corpus, characters)

        low = corpus.lower()
        themes = [
            theme for theme, kws in THEME_KEYWORDS.items() if any(k in low for k in kws)
        ] or ["Character-Driven Narrative"]

        key_events = [
            f"Ch {c['chapter_number']} ({c['title']}): {self._first_sentences(c['content'], 1)}"
            for c in chapters[:5]
        ]

        analysis = {
            "summary": summary_bundle.get("extractive_summary") or story["description"],
            "plot": story["description"],
            "characters": characters,
            "character_descriptions": char_descriptions,
            "key_events": key_events,
            "chapter_summaries": chapter_summaries,
            "genre": story["genre_name"],
            "mood": MOOD_MAP.get(story["genre_name"], "Expressive and engaging"),
            "themes": themes,
        }
        return {
            "agent": self.name,
            "ai_mode": "demo",
            "analysis": analysis,
            "tools_used": tools_used,
        }


story_analysis_agent = StoryAnalysisAgent()

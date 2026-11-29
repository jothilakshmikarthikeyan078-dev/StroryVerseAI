"""StoryVerse AI — AI Writing Assistant Agent (Draft-Only; Never Auto-Publishes)."""
from __future__ import annotations

from typing import Any
from backend.services.gemini_client import gemini_client


class AIWritingAssistantAgent:
    """Provides creative writing assistance strictly as editable draft suggestions."""

    name = "AIWritingAssistantAgent"

    TASK_PROMPTS = {
        "titles": "Suggest 5 evocative, original story titles matching this premise and genre.",
        "description": "Write a compelling, spoiler-free 2-3 sentence story synopsis for readers.",
        "characters": "Suggest 5 memorable character names with character traits and plot roles.",
        "continue": "Continue the author's story smoothly for 2 paragraphs while preserving their exact tone, characters, and creative direction.",
        "dialogue": "Write a natural, expressive 4-6 line dialogue scene matching the author's premise and character voices.",
        "grammar": "Improve grammar, clarity, and narrative rhythm while preserving the author's original voice and meaning.",
        "ideas": "Propose 4 creative plot twists or scene ideas building on this draft without overriding the author's direction.",
        "outline": "Organize this premise into a clean 4-chapter story outline.",
    }

    def assist(self, task: str, text: str, genre: str = "Fantasy") -> dict[str, Any]:
        task_key = task if task in self.TASK_PROMPTS else "ideas"
        instruction = self.TASK_PROMPTS[task_key]

        if gemini_client.is_live():
            gem = gemini_client.generate_text(
                system_prompt=(
                    "You are StoryVerse AI's Writing Assistant. Help the author brainstorm, continue, or polish drafts "
                    "while preserving their original creative direction. Never overwrite without permission. "
                    f"Task: {instruction}"
                ),
                user_prompt=f"Genre: {genre}\nAuthor Input:\n{text[:3500]}",
                temperature=0.65,
            )
            if gem["mode"] == "live" and gem["text"]:
                return {
                    "agent": self.name,
                    "ai_mode": "live",
                    "task": task_key,
                    "auto_published": False,
                    "suggestion": gem["text"],
                }

        cleaned = text.strip()
        snippet = cleaned[:180]
        demo_map = {
            "titles": (
                f"1. Echoes of the {genre} Horizon\n"
                f"2. The Lantern Beyond {genre} Keep\n"
                "3. Threads of Ash and Starlight\n"
                "4. Letters to an Uncharted Shore\n"
                "5. The Seventh Clockwork Tide"
            ),
            "description": (
                f"Set within a vivid {genre} world, this story follows a determined protagonist navigating "
                f"the events sparked by: \"{snippet}...\". Every choice draws allies and secrets closer to a turning point."
            ),
            "characters": (
                "1. Kaelen Rao — Sharp-eyed archivist who notices what others overlook.\n"
                "2. Mira Selvam — Resourceful navigator carrying an unspoken vow.\n"
                "3. Vesper Vance — Quiet mentor hiding a map inside an old pocket watch.\n"
                "4. Tara Menon — Bold courier who knows every back-alley shortcut."
            ),
            "continue": (
                f"{cleaned}\n\n"
                f"For a long moment, the silence hung between the lanterns before the next clue came into focus. "
                f"Nothing in their earlier preparation had accounted for what waited just beyond the threshold—yet stepping back was no longer an option."
            ),
            "dialogue": (
                "\"You saw the seal on the door, didn't you?\" Mira asked, lowering the lantern.\n"
                "\"Only half of it,\" Kaelen replied, tracing the weathered bronze. \"The rest was scratched away long before we arrived.\"\n"
                "\"Then whoever left this behind wanted us to reach the vault—not open it.\""
            ),
            "grammar": (
                "Grammar & Readability Suggestion (Demo Mode):\n"
                f"{cleaned}\n\n"
                "Editorial notes: Vary sentence length around key reveals, prefer concrete sensory verbs, and separate spoken dialogue into distinct paragraphs."
            ),
            "ideas": (
                "Creative Scene Ideas:\n"
                "• Introduce an unexpected witness who holds half of the missing clue.\n"
                "• Shift the scene to a quiet moment before the storm to sharpen emotional stakes.\n"
                "• Mirror an image from the opening paragraph at the chapter's final line."
            ),
            "outline": (
                f"4-Chapter {genre} Outline:\n"
                "Chapter 1: Inciting discovery and world stakes.\n"
                "Chapter 2: First alliance and rising complication.\n"
                "Chapter 3: Midpoint reversal where a trusted assumption breaks.\n"
                "Chapter 4: Climax and resonant aftermath."
            ),
        }
        return {
            "agent": self.name,
            "ai_mode": "demo",
            "task": task_key,
            "auto_published": False,
            "suggestion": demo_map[task_key],
        }


writing_agent = AIWritingAssistantAgent()

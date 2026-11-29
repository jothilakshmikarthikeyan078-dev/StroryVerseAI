"""StoryVerse AI — RAG-Grounded AI Reading Companion Agent."""
from __future__ import annotations

import re
from typing import Any

from backend.services.gemini_client import gemini_client
from backend.services.rag_engine import rag_engine
from backend.tools import story_tools


class AIReadingCompanionAgent:
    """Answers story/chapter questions strictly grounded in retrieved DB chapter passages."""

    name = "AIReadingCompanionAgent"

    def answer(
        self,
        question: str,
        story_id: int | None = None,
        chapter_id: int | None = None,
        selected_text: str = "",
        conversation_history: list[dict[str, str]] | None = None,
    ) -> dict[str, Any]:
        tools_used: list[str] = []
        if not story_id:
            return {
                "agent": self.name,
                "ai_mode": "demo",
                "reply": (
                    "Please open a story or chapter first so I can read its actual text from the database "
                    "and answer questions grounded in that story."
                ),
                "tools_used": tools_used,
            }

        story = story_tools.get_story_details(story_id)
        tools_used.append("get_story_details")
        if not story:
            return {
                "agent": self.name,
                "ai_mode": "demo",
                "reply": "I could not find that story in the database.",
                "tools_used": tools_used,
            }

        chapters = story.get("chapters") or []
        max_chapter_num = max((c["chapter_number"] for c in chapters), default=0)

        ch_match = re.search(r"\bchapter\s+(\d+)\b", question or "", flags=re.IGNORECASE)
        if ch_match:
            req_num = int(ch_match.group(1))
            if req_num > max_chapter_num or req_num < 1:
                return {
                    "agent": self.name,
                    "ai_mode": "live" if gemini_client.is_live() else "demo",
                    "reply": (
                        f"'{story['title']}' currently has {max_chapter_num} available chapter(s). "
                        f"Chapter {req_num} is not available in the database, so I cannot summarize or invent events from it."
                    ),
                    "tools_used": tools_used,
                }
            target_ch = story_tools.get_chapter_content(story_id, chapter_number=req_num)
            tools_used.append("get_chapter_content")
            if target_ch:
                chapter_id = target_ch["id"]

        current_chapter = None
        if chapter_id:
            current_chapter = story_tools.get_chapter_content(story_id, chapter_id=chapter_id)
            if "get_chapter_content" not in tools_used:
                tools_used.append("get_chapter_content")

        history_hint = " ".join(
            turn.get("content", "") for turn in (conversation_history or [])[-2:]
        ).strip()
        rag_query = f"{question} {selected_text} {history_hint[:200]}".strip()
        rag_result = rag_engine.retrieve(story_id=story_id, query=rag_query, top_k=4, chapter_id=chapter_id)
        passages = rag_result["passages"]
        tools_used.append(f"rag_retrieve({rag_result['method']})")

        context_blocks: list[str] = [
            f"Story Title: {story['title']} (Genre: {story['genre_name']}, Language: {story['language']})",
            f"Synopsis: {story['description']}",
        ]
        if current_chapter:
            context_blocks.append(
                f"Active Chapter {current_chapter['chapter_number']}: {current_chapter['title']}\n{current_chapter['content'][:2200]}"
            )
        if selected_text:
            context_blocks.append(f"Highlighted Passage:\n{selected_text}")
        for idx, p in enumerate(passages, 1):
            context_blocks.append(
                f"Retrieved Excerpt {idx} (Ch {p['chapter_number']} - {p['chapter_title']}):\n{p['text']}"
            )
        if conversation_history:
            recent_turns = "\n".join(
                f"{t.get('role', 'user').title()}: {t.get('content', '')[:300]}"
                for t in conversation_history[-4:]
            )
            context_blocks.append(f"Recent Reading Session Conversation:\n{recent_turns}")

        full_context = "\n\n".join(context_blocks)

        if gemini_client.is_live():
            gem = gemini_client.generate_text(
                system_prompt=(
                    "You are StoryVerse AI's Reading Companion. Answer ONLY using the provided story context. "
                    "Do NOT invent plot events, characters, or unavailable chapters. "
                    "Maintain continuity with the recent reading session conversation when answering follow-ups. "
                    "If the user asks for an explanation in another language (such as Tamil), translate/explain clearly in that language while staying faithful to the text."
                ),
                user_prompt=f"Context:\n{full_context}\n\nReader Question: {question}",
            )
            if gem["mode"] == "live" and gem["text"]:
                return {
                    "agent": self.name,
                    "ai_mode": "live",
                    "reply": gem["text"],
                    "passages": passages,
                    "tools_used": tools_used,
                }

        q_low = (question or "").lower()
        if "summarize" in q_low or "summary" in q_low:
            summary_data = story_tools.generate_story_summary(story_id, chapter_id=chapter_id)
            tools_used.append("generate_story_summary")
            reply = (
                f"Summary of '{story['title']}'"
                + (f" — Chapter {summary_data['chapter_number']}: {summary_data['chapter_title']}" if summary_data.get("scope") == "chapter" else "")
                + f":\n{summary_data.get('extractive_summary', story['description'])}\n\n"
                "(Demo Mode: extractive summary from database text without a live Gemini API key.)"
            )
        elif "tamil" in q_low:
            snippet = selected_text or (passages[0]["text"] if passages else story["description"])
            reply = (
                "Demo Mode Notice: Live Gemini translation is inactive because GEMINI_API_KEY is not configured.\n\n"
                f"தமிழ் சுருக்கம் (Grounded Excerpt Summary): '{story['title']}' கதையின் இந்தப் பகுதி — "
                f"\"{snippet[:220]}...\" — கதையின் முக்கிய நிகழ்வையும் கதாபாத்திர சூழலையும் விளக்குகிறது. "
                "முழுமையான தமிழ் மொழிபெயர்ப்புக்கு .env கோப்பில் GEMINI_API_KEY இணைக்கவும்."
            )
        elif passages:
            top_excerpts = "\n\n".join(
                f"• [Ch {p['chapter_number']}: {p['chapter_title']}] {p['text']}"
                for p in passages[:2]
            )
            reply = (
                f"Based on the retrieved text from '{story['title']}':\n\n{top_excerpts}\n\n"
                "(Demo Mode: retrieved via local Sentence-Transformer + FAISS RAG index without a live Gemini API key.)"
            )
        else:
            reply = (
                f"'{story['title']}' currently has no chapter passages matching your query yet. "
                "Summary: " + story["description"]
            )

        return {
            "agent": self.name,
            "ai_mode": "demo",
            "reply": reply,
            "passages": passages,
            "tools_used": tools_used,
        }


companion_agent = AIReadingCompanionAgent()

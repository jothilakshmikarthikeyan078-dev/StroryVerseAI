"""StoryVerse AI — Central Multi-Agent Orchestrator."""
from __future__ import annotations

from typing import Any

from backend.agents.analysis_agent import story_analysis_agent
from backend.agents.companion_agent import companion_agent
from backend.agents.recommendation_agent import recommendation_agent
from backend.agents.theme_agent import adaptive_theme_agent
from backend.agents.writing_agent import writing_agent
from backend.tools import story_tools


class OrchestratorAgent:
    """Understands user requests, coordinates specialized agents, and handles errors safely."""

    name = "OrchestratorAgent"

    def handle_chat(
        self,
        message: str,
        user_id: int | None = None,
        story_id: int | None = None,
        chapter_id: int | None = None,
        selected_text: str = "",
        conversation_history: list[dict[str, str]] | None = None,
        exclude_recommendation_ids: list[int] | None = None,
    ) -> dict[str, Any]:
        msg = (message or "").strip()
        low = msg.lower()
        tools_used: list[str] = []

        try:
            # 1. Bookmark action via DB tool
            if user_id and story_id and ("bookmark" in low or "save this story" in low):
                bm = story_tools.save_bookmark(user_id, story_id, chapter_id)
                tools_used.append("save_bookmark")
                state_txt = "saved to your bookmarks" if bm["bookmarked"] else "removed from your bookmarks"
                return {
                    "agent": self.name,
                    "ai_mode": "demo",
                    "reply": f"Done — this {'chapter' if chapter_id else 'story'} has been {state_txt}.",
                    "tools_used": tools_used,
                }

            wants_recommend = any(
                kw in low for kw in ["recommend", "suggest", "similar", "what should i read", "find me a"]
            )
            wants_analysis = bool(story_id) and any(
                kw in low for kw in ["analyze", "analyse", "themes", "mood of this story", "story analysis", "plot"]
            )

            # 2. Multi-agent coordination: Analyze current story AND recommend similar ones
            if wants_analysis and wants_recommend and story_id:
                ana = story_analysis_agent.analyze(story_id)
                rec = recommendation_agent.recommend(
                    user_id=user_id,
                    query_text=msg,
                    story_id=story_id,
                    exclude_ids=exclude_recommendation_ids,
                    limit=3,
                )
                theme_res = adaptive_theme_agent.resolve_theme(story_id=story_id)["theme"]
                a = ana.get("analysis") or {}
                reply = (
                    f"Story Analysis ({a.get('genre', '')}):\n"
                    f"• Summary: {a.get('summary', '')}\n"
                    f"• Themes: {', '.join(a.get('themes', [])) or 'N/A'}\n\n"
                    f"{rec['reply']}"
                )
                ai_mode = "live" if "live" in {ana.get("ai_mode"), rec.get("ai_mode")} else "demo"
                return {
                    "agent": f"{self.name} → {ana['agent']} + {rec['agent']}",
                    "ai_mode": ai_mode,
                    "reply": reply,
                    "analysis": a,
                    "recommendations": rec.get("recommendations", []),
                    "recommended_ids": rec.get("recommended_ids", []),
                    "theme": theme_res,
                    "tools_used": list(dict.fromkeys(ana["tools_used"] + rec["tools_used"])),
                }

            # 3. Recommendation intent
            if wants_recommend:
                rec_res = recommendation_agent.recommend(
                    user_id=user_id,
                    query_text=msg,
                    story_id=story_id,
                    exclude_ids=exclude_recommendation_ids,
                    limit=4,
                )
                theme_res = None
                if rec_res.get("recommendations"):
                    top_genre = (
                        rec_res["recommendations"][0].get("genre_theme_key")
                        or rec_res["recommendations"][0].get("genre_name")
                    )
                    theme_res = adaptive_theme_agent.resolve_theme(genre=top_genre)["theme"]
                return {
                    "agent": f"{self.name} → {rec_res['agent']}",
                    "ai_mode": rec_res["ai_mode"],
                    "reply": rec_res["reply"],
                    "recommendations": rec_res["recommendations"],
                    "recommended_ids": rec_res.get("recommended_ids", []),
                    "theme": theme_res,
                    "tools_used": rec_res["tools_used"],
                }

            # 4. Story analysis intent
            if wants_analysis and story_id:
                ana = story_analysis_agent.analyze(story_id)
                theme_res = adaptive_theme_agent.resolve_theme(story_id=story_id)["theme"]
                a = ana.get("analysis") or {}
                reply = (
                    f"Story Analysis:\n"
                    f"• Summary: {a.get('summary', '')}\n"
                    f"• Genre & Mood: {a.get('genre', '')} — {a.get('mood', '')}\n"
                    f"• Characters: {', '.join(a.get('characters', [])) or 'N/A'}\n"
                    f"• Themes: {', '.join(a.get('themes', [])) or 'N/A'}"
                )
                return {
                    "agent": f"{self.name} → {ana['agent']}",
                    "ai_mode": ana["ai_mode"],
                    "reply": reply,
                    "analysis": a,
                    "theme": theme_res,
                    "tools_used": ana["tools_used"],
                }

            # 5. Writing assistance intent
            if any(
                kw in low
                for kw in [
                    "title idea",
                    "writing idea",
                    "improve grammar",
                    "character name",
                    "help me write",
                    "continue story",
                    "write dialogue",
                ]
            ):
                task = "titles" if "title" in low else "grammar" if "grammar" in low else "dialogue" if "dialogue" in low else "ideas"
                w = writing_agent.assist(task=task, text=msg)
                return {
                    "agent": f"{self.name} → {w['agent']}",
                    "ai_mode": w["ai_mode"],
                    "reply": w["suggestion"],
                    "tools_used": [],
                }

            # 6. Theme preview intent
            if "theme" in low or "atmosphere" in low:
                for g in ["fantasy", "romance", "horror", "adventure", "mystery", "sci-fi"]:
                    if g in low:
                        th = adaptive_theme_agent.resolve_theme(genre=g)
                        return {
                            "agent": f"{self.name} → {th['agent']}",
                            "ai_mode": "demo",
                            "reply": f"Switched atmosphere to {th['theme']['theme_name']} ({th['theme']['mood']}).",
                            "theme": th["theme"],
                            "tools_used": th["tools_used"],
                        }

            # 7. Reading companion (RAG-grounded Q&A + reading session continuity)
            if story_id or any(kw in low for kw in ["chapter", "character", "summarize", "explain", "tamil", "passage", "who is", "what happened"]):
                comp = companion_agent.answer(
                    question=msg,
                    story_id=story_id,
                    chapter_id=chapter_id,
                    selected_text=selected_text,
                    conversation_history=conversation_history,
                )
                theme_res = adaptive_theme_agent.resolve_theme(story_id=story_id)["theme"] if story_id else None
                return {
                    "agent": f"{self.name} → {comp['agent']}",
                    "ai_mode": comp["ai_mode"],
                    "reply": comp["reply"],
                    "passages": comp.get("passages", []),
                    "theme": theme_res,
                    "tools_used": comp["tools_used"],
                }

            # 8. General discovery fallback -> search DB + recommend
            matches = story_tools.search_stories(query=msg, limit=4)
            tools_used.append("search_stories")
            if matches:
                titles = "\n".join(f"• {m['title']} ({m['genre_name']} by {m['author_name']})" for m in matches)
                return {
                    "agent": self.name,
                    "ai_mode": "demo",
                    "reply": f"I found these stories matching '{msg}':\n{titles}",
                    "recommendations": matches,
                    "recommended_ids": [m["id"] for m in matches],
                    "tools_used": tools_used,
                }

            rec_res = recommendation_agent.recommend(
                user_id=user_id,
                query_text=msg,
                exclude_ids=exclude_recommendation_ids,
                limit=3,
            )
            return {
                "agent": f"{self.name} → {rec_res['agent']}",
                "ai_mode": rec_res["ai_mode"],
                "reply": rec_res["reply"],
                "recommendations": rec_res["recommendations"],
                "recommended_ids": rec_res.get("recommended_ids", []),
                "tools_used": rec_res["tools_used"],
            }
        except Exception as exc:
            return {
                "agent": self.name,
                "ai_mode": "demo",
                "reply": f"An AI agent encountered a temporary error while processing your request: {exc}",
                "error": str(exc),
                "tools_used": tools_used,
            }

    def coordinate_recommend(
        self,
        user_id: int | None = None,
        query_text: str = "",
        story_id: int | None = None,
        exclude_ids: list[int] | None = None,
    ) -> dict[str, Any]:
        res = recommendation_agent.recommend(
            user_id=user_id,
            query_text=query_text,
            story_id=story_id,
            exclude_ids=exclude_ids,
        )
        res["orchestrated_by"] = self.name
        return res

    def coordinate_analysis(self, story_id: int) -> dict[str, Any]:
        res = story_analysis_agent.analyze(story_id)
        if res.get("analysis"):
            res["theme"] = adaptive_theme_agent.resolve_theme(story_id=story_id)["theme"]
        res["orchestrated_by"] = self.name
        return res

    def coordinate_theme(self, story_id: int | None = None, genre: str | None = None) -> dict[str, Any]:
        res = adaptive_theme_agent.resolve_theme(story_id=story_id, genre=genre)
        res["orchestrated_by"] = self.name
        return res

    def coordinate_writing(self, task: str, text: str, genre: str = "Fantasy") -> dict[str, Any]:
        res = writing_agent.assist(task=task, text=text, genre=genre)
        res["agent"] = f"{self.name} → {res['agent']}"
        res["orchestrated_by"] = self.name
        return res


orchestrator_agent = OrchestratorAgent()

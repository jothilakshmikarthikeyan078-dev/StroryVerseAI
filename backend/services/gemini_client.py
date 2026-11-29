"""StoryVerse AI — Google Gemini API Service with explicit Demo Mode fallback."""
from __future__ import annotations

import json
import re
from typing import Any

from backend.config import Config

try:
    from google import genai
    from google.genai import types
except Exception:  # pragma: no cover
    genai = None
    types = None


class GeminiClient:
    """Thin wrapper over google-genai that never fakes live connectivity."""

    def __init__(self) -> None:
        self.api_key = Config.GEMINI_API_KEY
        self.model = Config.GEMINI_MODEL
        self._client = None
        if self.api_key and genai is not None:
            try:
                self._client = genai.Client(api_key=self.api_key)
            except Exception:
                self._client = None

    def is_live(self) -> bool:
        return bool(self.api_key and self._client is not None)

    def generate_text(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.4,
    ) -> dict[str, Any]:
        if not self.is_live():
            return {
                "mode": "demo",
                "text": None,
                "reason": "GEMINI_API_KEY is not configured; using local DB/RAG Demo Mode.",
            }
        try:
            config = None
            if types is not None:
                config = types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    temperature=temperature,
                )
            response = self._client.models.generate_content(
                model=self.model,
                contents=user_prompt,
                config=config,
            )
            text = (getattr(response, "text", None) or "").strip()
            if not text:
                return {"mode": "demo", "text": None, "reason": "Empty Gemini response."}
            return {"mode": "live", "text": text, "reason": None}
        except Exception as exc:
            return {"mode": "demo", "text": None, "reason": f"Gemini API unavailable: {exc}"}

    def generate_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        res = self.generate_text(
            system_prompt=f"{system_prompt}\nRespond ONLY with valid JSON.",
            user_prompt=user_prompt,
            temperature=0.2,
        )
        if res["mode"] != "live" or not res["text"]:
            return {"mode": "demo", "data": None, "reason": res["reason"]}
        raw = res["text"]
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.IGNORECASE | re.DOTALL).strip()
        try:
            return {"mode": "live", "data": json.loads(cleaned), "reason": None}
        except Exception as exc:
            return {"mode": "demo", "data": None, "reason": f"JSON parse error: {exc}"}


gemini_client = GeminiClient()

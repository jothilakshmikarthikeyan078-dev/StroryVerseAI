"""End-to-end integration test suite for StoryVerse AI."""
from __future__ import annotations

import io
import unittest
from unittest.mock import patch

from backend.app import create_app
from backend.database.connection import fetch_one
from backend.database.seed import seed_database
from backend.services.rate_limiter import SlidingWindowRateLimiter
from backend.tools import story_tools


class StoryVerseIntegrationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        seed_database()
        cls.app = create_app()
        cls.app.testing = True

    def setUp(self) -> None:
        self.client = self.app.test_client()

    def test_01_health_and_pages(self) -> None:
        res = self.client.get("/health")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["status"], "ok")
        self.assertIn(data["ai_mode"], {"demo", "live"})

        hz = self.client.get("/healthz")
        self.assertEqual(hz.status_code, 200)
        self.assertEqual(hz.get_json()["database"], "connected")

        for path in ["/", "/discover", "/auth", "/frontend/theme-engine.js", "/frontend/particles.js", "/frontend/voice-engine.js"]:
            with self.client.get(path) as page:
                self.assertEqual(page.status_code, 200, f"Failed GET {path}")
                if path == "/":
                    html = page.get_data(as_text=True)
                    self.assertIn("sv-voice-global-toggle", html)
                    self.assertIn("sv-ai-mic-btn", html)

    def test_02_discovery_and_story_detail_and_reader(self) -> None:
        res = self.client.get("/api/stories?genre=Fantasy")
        self.assertEqual(res.status_code, 200)
        stories = res.get_json()["stories"]
        self.assertGreaterEqual(len(stories), 1)
        sid = stories[0]["id"]

        detail_page = self.client.get(f"/stories/{sid}")
        self.assertEqual(detail_page.status_code, 200)

        detail_api = self.client.get(f"/api/stories/{sid}").get_json()
        self.assertGreaterEqual(len(detail_api["chapters"]), 1)
        cid = detail_api["chapters"][0]["id"]

        reader_page = self.client.get(f"/stories/{sid}/read/{cid}")
        self.assertEqual(reader_page.status_code, 200)
        reader_html = reader_page.get_data(as_text=True)
        self.assertIn("sv-voice-reader-bar", reader_html)
        self.assertIn("sv-vr-play", reader_html)

    def test_03_auth_writer_ownership_and_publish_gate(self) -> None:
        # Register new user with onboarding preferences
        reg = self.client.post(
            "/api/auth/register",
            json={
                "username": "test_writer_01",
                "email": "test_writer_01@storyverse.local",
                "password": "StrongPassword1!",
                "preferred_language": "Tamil",
                "favorite_genres": ["Fantasy", "Mystery"],
            },
        )
        self.assertIn(reg.status_code, (201, 409))
        if reg.status_code == 409:
            login = self.client.post(
                "/api/auth/login",
                json={"identifier": "test_writer_01@storyverse.local", "password": "StrongPassword1!"},
            )
            self.assertEqual(login.status_code, 200)

        genre_row = fetch_one("SELECT id FROM genres WHERE name = 'Fantasy'")
        self.assertIsNotNone(genre_row)

        # Create draft story with valid SVG cover upload
        svg_bytes = io.BytesIO(b'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"></svg>')
        created = self.client.post(
            "/api/writer/stories",
            data={
                "title": "Chronicles of the Sunlit Loom",
                "description": "An original tale of woven light and starships.",
                "genre_id": str(genre_row["id"]),
                "language": "English",
                "cover": (svg_bytes, "loom.svg"),
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(created.status_code, 201)
        new_story_id = created.get_json()["id"]

        # Cannot publish without explicit confirmation
        no_confirm = self.client.post(f"/api/writer/stories/{new_story_id}/publish", json={"confirmed": False})
        self.assertEqual(no_confirm.status_code, 400)

        # Add chapter then publish with explicit confirmation
        ch_res = self.client.post(
            f"/api/writer/stories/{new_story_id}/chapters",
            json={"title": "Chapter One: Threads", "content": "Weaver Kaelen lit the silver spindle before dawn.\n\nThe loom hummed with forgotten constellations."},
        )
        self.assertEqual(ch_res.status_code, 201)

        pub = self.client.post(f"/api/writer/stories/{new_story_id}/publish", json={"confirmed": True})
        self.assertEqual(pub.status_code, 200)
        self.assertEqual(pub.get_json()["status"], "published")

        # Bookmark, history, review, comment
        bm = self.client.post("/api/bookmarks", json={"story_id": new_story_id})
        self.assertEqual(bm.status_code, 200)
        self.assertTrue(bm.get_json()["bookmarked"])

        hist = self.client.post(
            "/api/reading-history",
            json={"story_id": new_story_id, "chapter_id": ch_res.get_json()["id"], "progress_percent": 75},
        )
        self.assertEqual(hist.status_code, 200)

        rev = self.client.post(
            f"/api/stories/{new_story_id}/reviews",
            json={"rating": 5, "comment": "Rich world-building!"},
        )
        self.assertEqual(rev.status_code, 201)

        # Authenticated pages render cleanly
        with self.client.get("/profile") as prof_res:
            self.assertEqual(prof_res.status_code, 200)
        with self.client.get("/writer") as writer_res:
            self.assertEqual(writer_res.status_code, 200)
            writer_html = writer_res.get_data(as_text=True)
            self.assertIn("sv-writer-mic-chapter", writer_html)
            self.assertIn("sv-writer-mic-prompt", writer_html)
            self.assertIn("sv-ai-accept-chapter", writer_html)

        # Clean up test-uploaded cover file and test story via owner delete
        detail = self.client.get(f"/api/stories/{new_story_id}").get_json()
        cover_path = detail["story"].get("cover_image", "")
        if cover_path.startswith("/uploads/"):
            import os
            disk_path = os.path.join("uploads", cover_path.split("/uploads/")[-1])
            if os.path.exists(disk_path):
                os.remove(disk_path)

        # Unauthorized edit by non-owner check (log in as second client)
        other_client = self.app.test_client()
        other_client.post(
            "/api/auth/login",
            json={"identifier": "maya@storyverse.local", "password": "StoryVerse123!"},
        )
        forbidden = other_client.post(f"/api/writer/stories/{new_story_id}/publish", json={"confirmed": True})
        self.assertEqual(forbidden.status_code, 403)

    def test_04_admin_rbac(self) -> None:
        # Non-admin blocked from /admin
        self.client.post("/api/auth/login", json={"identifier": "maya@storyverse.local", "password": "StoryVerse123!"})
        denied = self.client.get("/admin")
        self.assertEqual(denied.status_code, 302)

        # Admin allowed
        admin_login = self.client.post(
            "/api/auth/login",
            json={"identifier": "admin@storyverse.local", "password": "AdminVerse123!"},
        )
        self.assertEqual(admin_login.status_code, 200)
        allowed = self.client.get("/admin")
        self.assertEqual(allowed.status_code, 200)

        # Admin category creation + report resolution
        cat_res = self.client.post(
            "/api/admin/genres",
            json={"name": "Historical", "theme_key": "adventure", "description": "Period epics"},
        )
        self.assertIn(cat_res.status_code, (201, 409))

        stories = story_tools.search_stories(limit=1)
        rep = self.client.post(
            f"/api/stories/{stories[0]['id']}/report",
            json={"reason": "Moderation queue verification test."},
        )
        self.assertEqual(rep.status_code, 201)
        rep_id = rep.get_json()["id"]
        res_rep = self.client.post(f"/api/admin/reports/{rep_id}/resolve", json={"status": "dismissed"})
        self.assertEqual(res_rep.status_code, 200)

    def test_05_agent_tools_and_orchestrator_and_rag(self) -> None:
        stories = story_tools.search_stories(query="Astrolabe", limit=5)
        self.assertGreaterEqual(len(stories), 1)
        sid = stories[0]["id"]
        details = story_tools.get_story_details(sid)
        self.assertIsNotNone(details)
        ch = story_tools.get_chapter_content(sid, chapter_number=1)
        self.assertIsNotNone(ch)
        summary = story_tools.generate_story_summary(sid, chapter_id=ch["id"])
        self.assertTrue(summary["found"])

        # Recommend via AI endpoint
        rec = self.client.post("/api/ai/chat", json={"message": "Recommend a fantasy story."})
        self.assertEqual(rec.status_code, 200)
        rec_data = rec.get_json()
        self.assertIn("StoryRecommendationAgent", rec_data["agent"])
        self.assertGreaterEqual(len(rec_data["recommendations"]), 1)

        # RAG Reading Companion grounded answer + unavailable chapter guard
        comp = self.client.post(
            "/api/ai/chat",
            json={"message": "Who is Lyra and what did she find?", "story_id": sid, "chapter_id": ch["id"]},
        )
        self.assertEqual(comp.status_code, 200)
        self.assertIn("AIReadingCompanionAgent", comp.get_json()["agent"])

        guard = self.client.post(
            "/api/ai/chat",
            json={"message": "Summarize chapter 99.", "story_id": sid, "chapter_id": ch["id"]},
        )
        self.assertEqual(guard.status_code, 200)
        self.assertIn("not available", guard.get_json()["reply"].lower())

        # Story Analysis Agent (expanded chapter summaries & events)
        ana = self.client.post("/api/ai/analyze", json={"story_id": sid})
        self.assertEqual(ana.status_code, 200)
        ana_data = ana.get_json()
        self.assertIn("themes", ana_data["analysis"])
        self.assertIn("chapter_summaries", ana_data["analysis"])
        self.assertIn("key_events", ana_data["analysis"])
        self.assertEqual(ana_data["orchestrated_by"], "OrchestratorAgent")

        # Multi-agent orchestration (Analysis + Recommendation + Theme)
        combo = self.client.post(
            "/api/ai/chat",
            json={"message": "Analyze this story and recommend similar stories.", "story_id": sid},
        )
        self.assertEqual(combo.status_code, 200)
        combo_data = combo.get_json()
        self.assertIn("StoryAnalysisAgent", combo_data["agent"])
        self.assertIn("StoryRecommendationAgent", combo_data["agent"])
        self.assertIn("theme", combo_data)

        # Adaptive Theme Agent
        th = self.client.post("/api/ai/theme", json={"story_id": sid})
        self.assertEqual(th.status_code, 200)
        self.assertEqual(th.get_json()["theme"]["theme_key"], "fantasy")

        # Writing Assistant never auto-publishes & routes via Orchestrator
        self.client.post("/api/auth/login", json={"identifier": "maya@storyverse.local", "password": "StoryVerse123!"})
        for task_name in ("titles", "continue", "dialogue"):
            wa = self.client.post(
                "/api/ai/writing-assist",
                json={"task": task_name, "text": "Lyra looked across the floating archipelago.", "genre": "Fantasy"},
            )
            self.assertEqual(wa.status_code, 200)
            wa_data = wa.get_json()
            self.assertFalse(wa_data["auto_published"])
            self.assertEqual(wa_data["orchestrated_by"], "OrchestratorAgent")

    def test_06_rate_limiter_and_gemini_live_mock(self) -> None:
        limiter = SlidingWindowRateLimiter(max_per_minute=2)
        self.assertTrue(limiter.allow("u1")[0])
        self.assertTrue(limiter.allow("u1")[0])
        self.assertFalse(limiter.allow("u1")[0])

        with patch("backend.agents.writing_agent.gemini_client.is_live", return_value=True), patch(
            "backend.agents.writing_agent.gemini_client.generate_text",
            return_value={"mode": "live", "text": "1. Starlight Compass\n2. Skyward Astrolabe", "reason": None},
        ):
            self.client.post("/api/auth/login", json={"identifier": "maya@storyverse.local", "password": "StoryVerse123!"})
            wa = self.client.post(
                "/api/ai/writing-assist",
                json={"task": "titles", "text": "Floating sky islands", "genre": "Fantasy"},
            )
            self.assertEqual(wa.status_code, 200)
            self.assertEqual(wa.get_json()["ai_mode"], "live")
            self.assertIn("Starlight Compass", wa.get_json()["suggestion"])

    def test_07_production_url_parser_and_faiss_persistence(self) -> None:
        from pathlib import Path
        from backend.config import _parse_mysql_url, Config
        from backend.services.rag_engine import StoryRAGEngine

        parsed = _parse_mysql_url("mysql://user_1:p%40ss@db.example.com:3307/storyverse_prod")
        self.assertEqual(parsed["host"], "db.example.com")
        self.assertEqual(parsed["port"], 3307)
        self.assertEqual(parsed["user"], "user_1")
        self.assertEqual(parsed["password"], "p@ss")
        self.assertEqual(parsed["db"], "storyverse_prod")

        stories = story_tools.search_stories(limit=1)
        sid = stories[0]["id"]
        engine_a = StoryRAGEngine()
        res_a = engine_a.retrieve(sid, "sky astrolabe", top_k=2)
        self.assertGreaterEqual(len(res_a["passages"]), 1)

        faiss_file = Path(Config.FAISS_INDEX_DIR) / f"story_{sid}.faiss"
        meta_file = Path(Config.FAISS_INDEX_DIR) / f"story_{sid}.json"
        self.assertTrue(meta_file.exists())
        self.assertTrue(faiss_file.exists())

        # New engine instance simulates server restart loading persisted FAISS index from disk
        engine_b = StoryRAGEngine()
        res_b = engine_b.retrieve(sid, "sky astrolabe", top_k=2)
        self.assertEqual(len(res_b["passages"]), len(res_a["passages"]))

        # Verify ProxyFix WSGI middleware promotes X-Forwarded-Proto: https to wsgi.url_scheme=https
        from werkzeug.test import EnvironBuilder
        env = EnvironBuilder(path="/health", headers={"X-Forwarded-Proto": "https"}).get_environ()
        captured = {}

        def _start_resp(status, headers):
            captured["status"] = status

        self.app.wsgi_app(env, _start_resp)
        self.assertEqual(env.get("wsgi.url_scheme"), "https")
        self.assertEqual(captured.get("status"), "200 OK")

    def test_08_backup_and_restore_roundtrip(self) -> None:
        import tempfile
        from scripts.backup_db import create_backup
        from scripts.restore_db import inspect_backup, restore_backup

        with tempfile.TemporaryDirectory() as tmp_dir:
            archive = create_backup(output_dir=tmp_dir, retention_days=7)
            self.assertTrue(archive.exists())

            info = inspect_backup(archive)
            self.assertGreaterEqual(info["counts"]["stories"], 6)
            self.assertGreaterEqual(info["counts"]["chapters"], 12)

            # Dry-run and confirmed restore preserve data cleanly
            dry_counts = restore_backup(archive, confirm=False)
            self.assertEqual(dry_counts["stories"], info["counts"]["stories"])

            restored_counts = restore_backup(archive, confirm=True)
            self.assertEqual(restored_counts["stories"], info["counts"]["stories"])


if __name__ == "__main__":
    unittest.main(verbosity=2)

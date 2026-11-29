"""StoryVerse AI — Sentence-Transformers + Bounded Persistent FAISS RAG Engine."""
from __future__ import annotations

from collections import OrderedDict
import gc
import hashlib
import json
import logging
from pathlib import Path
import re
from typing import Any
import numpy as np

from backend.config import Config
from backend.models import story_model

logger = logging.getLogger(__name__)


def _read_linux_rss_mb() -> float | None:
    """Return current process RSS in MB on Linux containers, or None elsewhere."""
    statm = Path("/proc/self/statm")
    if not statm.exists():
        return None
    try:
        parts = statm.read_text(encoding="utf-8").split()
        if len(parts) >= 2:
            pages = int(parts[1])
            return (pages * 4096) / (1024 * 1024)
    except Exception:
        return None
    return None


class StoryRAGEngine:
    """Chunks story chapters, embeds lazily with bounded CPU threads, and persists FAISS indexes to disk."""

    def __init__(self) -> None:
        self._embedder = None
        self._embedder_attempted = False
        self._torch = None
        self._faiss = None
        self._faiss_attempted = False
        self._index_cache: OrderedDict[int, dict[str, Any]] = OrderedDict()

    def _index_dir(self) -> Path:
        path = Path(Config.FAISS_INDEX_DIR)
        path.mkdir(parents=True, exist_ok=True)
        return path

    def _disk_paths(self, story_id: int) -> tuple[Path, Path]:
        base = self._index_dir()
        return base / f"story_{story_id}.faiss", base / f"story_{story_id}.json"

    def _cache_put(self, story_id: int, bundle: dict[str, Any]) -> None:
        self._index_cache[story_id] = bundle
        self._index_cache.move_to_end(story_id)
        cap = max(1, Config.MAX_CACHED_STORY_INDEXES)
        while len(self._index_cache) > cap:
            self._index_cache.popitem(last=False)

    def _cache_get(self, story_id: int) -> dict[str, Any] | None:
        if story_id not in self._index_cache:
            return None
        self._index_cache.move_to_end(story_id)
        return self._index_cache[story_id]

    def _get_faiss(self):
        if self._faiss_attempted:
            return self._faiss
        self._faiss_attempted = True
        try:
            import faiss  # type: ignore

            self._faiss = faiss
        except Exception:  # pragma: no cover
            self._faiss = None
        return self._faiss

    def _get_embedder(self):
        if self._embedder_attempted:
            return self._embedder
        self._embedder_attempted = True
        if not Config.ENABLE_SENTENCE_TRANSFORMERS:
            return None

        rss_mb = _read_linux_rss_mb()
        if rss_mb is not None and rss_mb > 340:
            logger.warning(
                "Current process RSS is %.1f MB; skipping SentenceTransformer load to avoid 512 MB OOM and using lexical fallback.",
                rss_mb,
            )
            return None

        try:
            import torch  # type: ignore

            self._torch = torch
            try:
                torch.set_num_threads(max(1, Config.TORCH_NUM_THREADS))
            except Exception:
                pass
        except Exception:  # pragma: no cover
            self._torch = None

        try:
            from sentence_transformers import SentenceTransformer  # type: ignore
        except Exception as exc:  # pragma: no cover
            logger.warning("sentence_transformers import failed (%s); using lexical fallback.", exc)
            return None

        try:
            self._embedder = SentenceTransformer(Config.EMBEDDING_MODEL, local_files_only=True, device="cpu")
            self._embedder.eval()
        except Exception:
            if Config.HF_LOCAL_FILES_ONLY:
                logger.warning("Local SentenceTransformer cache missing and HF_LOCAL_FILES_ONLY=true; using lexical fallback.")
                self._embedder = None
            else:
                try:
                    self._embedder = SentenceTransformer(Config.EMBEDDING_MODEL, device="cpu")
                    self._embedder.eval()
                except Exception as exc:
                    logger.warning("SentenceTransformer unavailable (%s); using lexical fallback.", exc)
                    self._embedder = None
        return self._embedder

    @staticmethod
    def _chunk_text(text: str, max_words: int = 90) -> list[str]:
        paragraphs = [p.strip() for p in re.split(r"\n{2,}", text or "") if p.strip()]
        chunks: list[str] = []
        for para in paragraphs:
            words = para.split()
            if len(words) <= max_words:
                chunks.append(para)
            else:
                for idx in range(0, len(words), max_words):
                    chunks.append(" ".join(words[idx : idx + max_words]))
        return chunks

    @staticmethod
    def _chapters_fingerprint(chapters: list[dict[str, Any]]) -> str:
        digest = hashlib.sha256()
        for ch in chapters:
            digest.update(f"{ch['id']}:{ch['chapter_number']}:{ch['title']}:".encode("utf-8"))
            digest.update((ch.get("content") or "").encode("utf-8"))
        return digest.hexdigest()

    def invalidate_story(self, story_id: int) -> None:
        self._index_cache.pop(story_id, None)
        faiss_path, meta_path = self._disk_paths(story_id)
        faiss_path.unlink(missing_ok=True)
        meta_path.unlink(missing_ok=True)

    def _load_from_disk(self, story_id: int, fingerprint: str) -> dict[str, Any] | None:
        faiss_path, meta_path = self._disk_paths(story_id)
        if not meta_path.exists():
            return None
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            if meta.get("fingerprint") != fingerprint:
                return None
            faiss_index = None
            faiss_mod = self._get_faiss() if Config.ENABLE_SENTENCE_TRANSFORMERS else None
            if faiss_mod is not None and faiss_path.exists():
                faiss_index = faiss_mod.read_index(str(faiss_path))
            bundle = {
                "passages": meta.get("passages", []),
                "faiss_index": faiss_index,
                "chapter_count": int(meta.get("chapter_count", 0)),
                "fingerprint": fingerprint,
            }
            self._cache_put(story_id, bundle)
            return bundle
        except Exception as exc:
            logger.warning("Failed loading persisted FAISS index for story %s: %s", story_id, exc)
            return None

    def _save_to_disk(self, story_id: int, bundle: dict[str, Any]) -> None:
        faiss_path, meta_path = self._disk_paths(story_id)
        try:
            faiss_mod = self._get_faiss() if bundle.get("faiss_index") is not None else None
            if faiss_mod is not None:
                faiss_mod.write_index(bundle["faiss_index"], str(faiss_path))
            payload = {
                "story_id": story_id,
                "fingerprint": bundle["fingerprint"],
                "chapter_count": bundle["chapter_count"],
                "passages": bundle["passages"],
            }
            meta_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        except Exception as exc:
            logger.warning("Failed persisting FAISS index for story %s: %s", story_id, exc)

    def build_story_index(self, story_id: int) -> dict[str, Any]:
        chapters = story_model.list_chapters(story_id)
        fingerprint = self._chapters_fingerprint(chapters)

        disk_bundle = self._load_from_disk(story_id, fingerprint)
        if disk_bundle is not None:
            return disk_bundle

        passages: list[dict[str, Any]] = []
        for ch in chapters:
            for chunk in self._chunk_text(ch["content"]):
                passages.append(
                    {
                        "story_id": story_id,
                        "chapter_id": ch["id"],
                        "chapter_number": ch["chapter_number"],
                        "chapter_title": ch["title"],
                        "text": chunk,
                    }
                )

        embedder = self._get_embedder()
        faiss_index = None
        if passages and embedder is not None:
            texts = [p["text"] for p in passages]
            try:
                if self._torch is not None:
                    with self._torch.no_grad():
                        vecs = embedder.encode(
                            texts,
                            batch_size=4,
                            show_progress_bar=False,
                            normalize_embeddings=True,
                            convert_to_numpy=True,
                        )
                else:
                    vecs = embedder.encode(
                        texts,
                        batch_size=4,
                        show_progress_bar=False,
                        normalize_embeddings=True,
                        convert_to_numpy=True,
                    )
                vectors = np.asarray(vecs, dtype="float32")
                del vecs
                faiss_mod = self._get_faiss()
                if faiss_mod is not None and vectors.ndim == 2 and vectors.shape[0] > 0:
                    faiss_index = faiss_mod.IndexFlatIP(vectors.shape[1])
                    faiss_index.add(vectors)
                del vectors
            except MemoryError:
                logger.warning("MemoryError encoding story %s; falling back to lexical retrieval.", story_id)
                faiss_index = None
            finally:
                del texts
                gc.collect()

        bundle = {
            "passages": passages,
            "faiss_index": faiss_index,
            "chapter_count": len(chapters),
            "fingerprint": fingerprint,
        }
        self._cache_put(story_id, bundle)
        self._save_to_disk(story_id, bundle)
        return bundle

    def retrieve(
        self,
        story_id: int,
        query: str,
        top_k: int = 4,
        chapter_id: int | None = None,
    ) -> dict[str, Any]:
        bundle = self._cache_get(story_id) or self.build_story_index(story_id)
        passages: list[dict[str, Any]] = bundle["passages"]
        if not passages:
            return {"passages": [], "chapter_count": bundle["chapter_count"], "method": "none"}

        embedder = self._get_embedder()
        if embedder is not None and bundle["faiss_index"] is not None:
            if self._torch is not None:
                with self._torch.no_grad():
                    q_vec = embedder.encode(
                        [query],
                        show_progress_bar=False,
                        normalize_embeddings=True,
                        convert_to_numpy=True,
                    )
            else:
                q_vec = embedder.encode(
                    [query],
                    show_progress_bar=False,
                    normalize_embeddings=True,
                    convert_to_numpy=True,
                )
            q_vec = np.asarray(q_vec, dtype="float32")
            k = min(len(passages), max(top_k * 2, 6))
            scores, indices = bundle["faiss_index"].search(q_vec, k)
            ranked: list[dict[str, Any]] = []
            for score, idx in zip(scores[0], indices[0]):
                if idx < 0 or idx >= len(passages):
                    continue
                item = dict(passages[idx])
                bonus = 0.08 if chapter_id and item["chapter_id"] == chapter_id else 0.0
                item["score"] = float(score) + bonus
                ranked.append(item)
            ranked.sort(key=lambda x: x["score"], reverse=True)
            return {
                "passages": ranked[:top_k],
                "chapter_count": bundle["chapter_count"],
                "method": "sentence-transformers+faiss",
            }

        q_tokens = set(re.findall(r"\w+", query.lower()))
        scored = []
        for p in passages:
            p_tokens = set(re.findall(r"\w+", p["text"].lower()))
            overlap = len(q_tokens & p_tokens)
            bonus = 2 if chapter_id and p["chapter_id"] == chapter_id else 0
            item = dict(p)
            item["score"] = float(overlap + bonus)
            scored.append(item)
        scored.sort(key=lambda x: x["score"], reverse=True)
        return {
            "passages": scored[:top_k],
            "chapter_count": bundle["chapter_count"],
            "method": "lexical",
        }


rag_engine = StoryRAGEngine()

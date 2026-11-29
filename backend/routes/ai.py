"""AI Multi-Agent REST API routes coordinated through the Orchestrator with rate limiting."""
from __future__ import annotations

from flask import Blueprint, g, jsonify, request, session

from backend.agents.orchestrator import orchestrator_agent
from backend.config import Config
from backend.routes.helpers import login_required
from backend.services.rate_limiter import SlidingWindowRateLimiter
from backend.services.validators import validate_non_empty

ai_bp = Blueprint("ai", __name__)
ai_limiter = SlidingWindowRateLimiter(max_per_minute=Config.AI_RATE_LIMIT_PER_MIN)


def _check_rate_limit():
    key = f"user:{g.current_user['id']}" if g.current_user else f"ip:{request.remote_addr or 'local'}"
    allowed, retry = ai_limiter.allow(key)
    if not allowed:
        return jsonify({"error": f"AI rate limit reached. Try again in {retry}s."}), 429
    return None


@ai_bp.route("/api/ai/chat", methods=["POST"])
def api_ai_chat():
    limited = _check_rate_limit()
    if limited:
        return limited

    data = request.get_json(silent=True) or {}
    try:
        message = validate_non_empty(data.get("message", ""), "Message", max_len=2000)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    story_id = data.get("story_id")
    chapter_id = data.get("chapter_id")
    sid_int = int(story_id) if story_id else None
    cid_int = int(chapter_id) if chapter_id else None
    selected_text = (data.get("selected_text") or "").strip()[:1500]
    uid = g.current_user["id"] if g.current_user else None

    # Reading-session conversation memory (scoped to current story in Flask session)
    session_key = f"companion_ctx_{sid_int or 'global'}"
    history = list(session.get(session_key) or [])
    recent_rec_ids = list(session.get("recent_recommended_ids") or [])

    result = orchestrator_agent.handle_chat(
        message=message,
        user_id=uid,
        story_id=sid_int,
        chapter_id=cid_int,
        selected_text=selected_text,
        conversation_history=history,
        exclude_recommendation_ids=recent_rec_ids,
    )

    if result.get("recommended_ids"):
        updated_ids = (recent_rec_ids + list(result["recommended_ids"]))[-12:]
        session["recent_recommended_ids"] = updated_ids

    if result.get("reply"):
        history.append({"role": "user", "content": message[:400]})
        history.append({"role": "assistant", "content": result["reply"][:500]})
        session[session_key] = history[-8:]

    return jsonify(result)


@ai_bp.route("/api/ai/recommend", methods=["GET", "POST"])
def api_ai_recommend():
    limited = _check_rate_limit()
    if limited:
        return limited
    data = request.get_json(silent=True) or {}
    query = request.args.get("q") or data.get("query", "")
    story_id = request.args.get("story_id", type=int) or data.get("story_id")
    uid = g.current_user["id"] if g.current_user else None
    recent_rec_ids = list(session.get("recent_recommended_ids") or [])
    result = orchestrator_agent.coordinate_recommend(
        user_id=uid,
        query_text=query,
        story_id=int(story_id) if story_id else None,
        exclude_ids=recent_rec_ids,
    )
    if result.get("recommended_ids"):
        session["recent_recommended_ids"] = (recent_rec_ids + list(result["recommended_ids"]))[-12:]
    return jsonify(result)


@ai_bp.route("/api/ai/analyze", methods=["POST"])
def api_ai_analyze():
    limited = _check_rate_limit()
    if limited:
        return limited
    data = request.get_json(silent=True) or {}
    story_id = data.get("story_id")
    if not story_id:
        return jsonify({"error": "story_id is required."}), 400
    result = orchestrator_agent.coordinate_analysis(int(story_id))
    if not result.get("analysis"):
        return jsonify({"error": result.get("error", "Story not found.")}), 404
    return jsonify(result)


@ai_bp.route("/api/ai/theme", methods=["POST"])
def api_ai_theme():
    data = request.get_json(silent=True) or {}
    story_id = data.get("story_id")
    genre = data.get("genre")
    result = orchestrator_agent.coordinate_theme(
        story_id=int(story_id) if story_id else None,
        genre=genre,
    )
    return jsonify(result)


@ai_bp.route("/api/ai/writing-assist", methods=["POST"])
@login_required
def api_ai_writing_assist():
    limited = _check_rate_limit()
    if limited:
        return limited
    data = request.get_json(silent=True) or {}
    try:
        text = validate_non_empty(data.get("text", ""), "Prompt text", max_len=4000)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    task = (data.get("task") or "ideas").strip()
    genre = (data.get("genre") or "Fantasy").strip()
    result = orchestrator_agent.coordinate_writing(task=task, text=text, genre=genre)
    return jsonify(result)

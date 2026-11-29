"""Public story discovery, details, reviews, comments, and reports API routes."""
from __future__ import annotations

from flask import Blueprint, g, jsonify, request

from backend.models import interaction_model, story_model
from backend.routes.helpers import login_required
from backend.services.validators import validate_non_empty

stories_bp = Blueprint("stories", __name__)


@stories_bp.route("/api/stories", methods=["GET"])
def api_list_stories():
    q = request.args.get("q", "").strip()
    genre = request.args.get("genre", "").strip()
    language = request.args.get("language", "").strip()
    author = request.args.get("author", "").strip()
    sort = request.args.get("sort", "trending").strip()
    limit = min(50, max(1, request.args.get("limit", default=20, type=int)))
    items = story_model.search_stories(
        query=q,
        genre=genre,
        language=language,
        author=author,
        sort=sort,
        limit=limit,
    )
    return jsonify({"stories": items})


@stories_bp.route("/api/stories/<int:story_id>", methods=["GET"])
def api_story_detail(story_id: int):
    story = story_model.get_story_by_id(story_id)
    if not story:
        return jsonify({"error": "Story not found."}), 404
    uid = g.current_user["id"] if g.current_user else None
    if story["status"] != "published" and (not g.current_user or (uid != story["author_id"] and g.current_user["role"] != "admin")):
        return jsonify({"error": "Story not found."}), 404
    chapters = story_model.list_chapters(story_id)
    reviews = interaction_model.list_story_reviews(story_id)
    return jsonify({"story": story, "chapters": chapters, "reviews": reviews})


@stories_bp.route("/api/stories/<int:story_id>/reviews", methods=["POST"])
@login_required
def api_add_review(story_id: int):
    story = story_model.get_story_by_id(story_id)
    if not story or story["status"] != "published":
        return jsonify({"error": "Story not available."}), 404
    data = request.get_json(silent=True) or {}
    try:
        rating = int(data.get("rating", 5))
        comment = validate_non_empty(data.get("comment", ""), "Review comment", max_len=1500)
    except (ValueError, TypeError) as exc:
        return jsonify({"error": str(exc)}), 400
    interaction_model.upsert_review(g.current_user["id"], story_id, rating, comment)
    return jsonify({"ok": True}), 201


@stories_bp.route("/api/chapters/<int:chapter_id>/comments", methods=["POST"])
@login_required
def api_add_comment(chapter_id: int):
    data = request.get_json(silent=True) or {}
    try:
        content = validate_non_empty(data.get("content", ""), "Comment", max_len=1000)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    cid = interaction_model.add_comment(g.current_user["id"], chapter_id, content)
    return jsonify({"id": cid}), 201


@stories_bp.route("/api/stories/<int:story_id>/report", methods=["POST"])
@login_required
def api_report_story(story_id: int):
    story = story_model.get_story_by_id(story_id)
    if not story:
        return jsonify({"error": "Story not found."}), 404
    data = request.get_json(silent=True) or {}
    try:
        reason = validate_non_empty(data.get("reason", ""), "Reason", max_len=500)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    rid = interaction_model.create_report(story_id, g.current_user["id"], reason)
    return jsonify({"id": rid, "status": "pending"}), 201

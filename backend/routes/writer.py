"""Writer Studio API routes with strict ownership & publish confirmation checks."""
from __future__ import annotations

from flask import Blueprint, g, jsonify, request

from backend.models import story_model
from backend.routes.helpers import login_required
from backend.services.rag_engine import rag_engine
from backend.services.uploads import save_cover_upload
from backend.services.validators import validate_language, validate_non_empty

writer_bp = Blueprint("writer", __name__)


def _check_owner(story: dict | None) -> tuple[bool, tuple | None]:
    if not story:
        return False, (jsonify({"error": "Story not found."}), 404)
    if story["author_id"] != g.current_user["id"] and g.current_user["role"] != "admin":
        return False, (jsonify({"error": "You are not authorized to modify this story."}), 403)
    return True, None


@writer_bp.route("/api/writer/stories", methods=["POST"])
@login_required
def api_create_story():
    try:
        title = validate_non_empty(request.form.get("title", ""), "Title", max_len=180)
        description = validate_non_empty(request.form.get("description", ""), "Description", max_len=4000)
        genre_id = int(request.form.get("genre_id", 0))
        language = validate_language(request.form.get("language", "English"))
        cover = save_cover_upload(request.files.get("cover")) or "/static/covers/default.svg"
    except (ValueError, TypeError) as exc:
        return jsonify({"error": str(exc)}), 400

    story_id = story_model.create_story(
        author_id=g.current_user["id"],
        genre_id=genre_id,
        title=title,
        description=description,
        language=language,
        cover_image=cover,
        status="draft",
    )
    return jsonify({"id": story_id, "status": "draft"}), 201


@writer_bp.route("/api/writer/stories/<int:story_id>", methods=["PUT"])
@login_required
def api_update_story(story_id: int):
    story = story_model.get_story_by_id(story_id)
    ok, err = _check_owner(story)
    if not ok:
        return err

    try:
        title = validate_non_empty(request.form.get("title", ""), "Title", max_len=180)
        description = validate_non_empty(request.form.get("description", ""), "Description", max_len=4000)
        genre_id = int(request.form.get("genre_id", 0))
        language = validate_language(request.form.get("language", "English"))
        cover = save_cover_upload(request.files.get("cover"))
    except (ValueError, TypeError) as exc:
        return jsonify({"error": str(exc)}), 400

    story_model.update_story(story_id, title, description, genre_id, language, cover)
    rag_engine.invalidate_story(story_id)
    return jsonify({"ok": True})


@writer_bp.route("/api/writer/stories/<int:story_id>/chapters", methods=["POST"])
@login_required
def api_add_chapter(story_id: int):
    story = story_model.get_story_by_id(story_id)
    ok, err = _check_owner(story)
    if not ok:
        return err

    data = request.get_json(silent=True) or {}
    try:
        title = validate_non_empty(data.get("title", ""), "Chapter title", max_len=180)
        content = validate_non_empty(data.get("content", ""), "Chapter content", max_len=60000)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    cid = story_model.add_chapter(story_id, title, content)
    rag_engine.invalidate_story(story_id)
    return jsonify({"id": cid}), 201


@writer_bp.route("/api/writer/stories/<int:story_id>/publish", methods=["POST"])
@login_required
def api_publish_story(story_id: int):
    story = story_model.get_story_by_id(story_id)
    ok, err = _check_owner(story)
    if not ok:
        return err

    data = request.get_json(silent=True) or {}
    if data.get("confirmed") is not True:
        return jsonify({"error": "Explicit user confirmation is required before publishing."}), 400

    chapters = story_model.list_chapters(story_id)
    if not chapters:
        return jsonify({"error": "Add at least one chapter before publishing."}), 400

    story_model.publish_story(story_id)
    return jsonify({"ok": True, "status": "published"})


@writer_bp.route("/api/writer/stories/<int:story_id>", methods=["DELETE"])
@login_required
def api_delete_story(story_id: int):
    story = story_model.get_story_by_id(story_id)
    ok, err = _check_owner(story)
    if not ok:
        return err
    story_model.delete_story(story_id)
    rag_engine.invalidate_story(story_id)
    return jsonify({"ok": True})

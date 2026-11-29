"""User library, bookmarks, reading history, follows, and preferences routes."""
from __future__ import annotations

from flask import Blueprint, flash, g, jsonify, redirect, request, url_for

from backend.models import interaction_model, user_model
from backend.routes.helpers import login_required
from backend.services.validators import validate_language

user_bp = Blueprint("user", __name__)


@user_bp.route("/api/bookmarks", methods=["POST"])
@login_required
def api_toggle_bookmark():
    data = request.get_json(silent=True) or {}
    story_id = data.get("story_id")
    chapter_id = data.get("chapter_id")
    if not story_id:
        return jsonify({"error": "story_id is required."}), 400
    bookmarked = interaction_model.toggle_bookmark(
        g.current_user["id"],
        int(story_id),
        int(chapter_id) if chapter_id else None,
    )
    return jsonify({"bookmarked": bookmarked})


@user_bp.route("/api/reading-history", methods=["POST"])
@login_required
def api_save_reading_history():
    data = request.get_json(silent=True) or {}
    story_id = data.get("story_id")
    chapter_id = data.get("chapter_id")
    progress = data.get("progress_percent", 0)
    if not story_id or not chapter_id:
        return jsonify({"error": "story_id and chapter_id are required."}), 400
    interaction_model.upsert_reading_history(
        g.current_user["id"],
        int(story_id),
        int(chapter_id),
        int(progress),
    )
    return jsonify({"ok": True})


@user_bp.route("/api/users/<int:author_id>/follow", methods=["POST"])
@login_required
def api_toggle_follow(author_id: int):
    if author_id == g.current_user["id"]:
        return jsonify({"error": "You cannot follow yourself."}), 400
    following = interaction_model.toggle_follow(g.current_user["id"], author_id)
    return jsonify({"following": following})


@user_bp.route("/profile/preferences", methods=["POST"])
@login_required
def update_preferences_form():
    pref_lang = validate_language(request.form.get("preferred_language", "English"))
    fav_genres = request.form.getlist("favorite_genres")
    bio = request.form.get("bio", "")
    user_model.update_user_preferences(g.current_user["id"], pref_lang, fav_genres, bio=bio)
    flash("Reading preferences updated.", "success")
    return redirect(url_for("pages.profile"))

"""Admin moderation and category management routes (RBAC protected)."""
from __future__ import annotations

from flask import Blueprint, jsonify, request

from backend.models import interaction_model, story_model
from backend.routes.helpers import admin_required
from backend.services.validators import validate_non_empty

admin_bp = Blueprint("admin", __name__)


@admin_bp.route("/api/admin/stories/<int:story_id>", methods=["DELETE"])
@admin_required
def api_admin_delete_story(story_id: int):
    story = story_model.get_story_by_id(story_id)
    if not story:
        return jsonify({"error": "Story not found."}), 404
    story_model.delete_story(story_id)
    return jsonify({"ok": True})


@admin_bp.route("/api/admin/reports/<int:report_id>/resolve", methods=["POST"])
@admin_required
def api_admin_resolve_report(report_id: int):
    data = request.get_json(silent=True) or {}
    status = data.get("status", "resolved")
    interaction_model.update_report_status(report_id, status)
    return jsonify({"ok": True, "status": status})


@admin_bp.route("/api/admin/genres", methods=["POST"])
@admin_required
def api_admin_add_genre():
    data = request.get_json(silent=True) or {}
    try:
        name = validate_non_empty(data.get("name", ""), "Category name", max_len=50)
        theme_key = validate_non_empty(data.get("theme_key", "default"), "Theme key", max_len=40)
        description = (data.get("description") or "").strip()[:255]
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    try:
        gid = story_model.create_genre(name, theme_key, description)
    except Exception:
        return jsonify({"error": "Category already exists."}), 409
    return jsonify({"id": gid, "name": name, "theme_key": theme_key}), 201

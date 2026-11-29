"""Authentication & onboarding routes (Form + REST JSON)."""
from __future__ import annotations

from flask import Blueprint, flash, g, jsonify, redirect, request, session, url_for

from backend.models import user_model
from backend.routes.helpers import login_required
from backend.services.validators import (
    validate_email,
    validate_language,
    validate_password,
    validate_username,
)

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/auth/register", methods=["POST"])
def register_form():
    try:
        username = validate_username(request.form.get("username", ""))
        email = validate_email(request.form.get("email", ""))
        password = validate_password(request.form.get("password", ""))
        pref_lang = validate_language(request.form.get("preferred_language", "English"))
        fav_genres = request.form.getlist("favorite_genres")

        if user_model.get_user_for_login(email) or user_model.get_user_for_login(username):
            flash("An account with that email or username already exists.", "error")
            return redirect(url_for("pages.auth_page"))

        uid = user_model.create_user(
            username=username,
            email=email,
            password=password,
            role="author",
            preferred_language=pref_lang,
            favorite_genres=fav_genres,
        )
        session["user_id"] = uid
        flash("Welcome to StoryVerse! Your reading profile is ready.", "success")
        return redirect(url_for("pages.home"))
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("pages.auth_page"))


@auth_bp.route("/auth/login", methods=["POST"])
def login_form():
    identifier = request.form.get("identifier", "").strip()
    password = request.form.get("password", "")
    user = user_model.get_user_for_login(identifier)
    if not user or not user_model.verify_password(password, user["password_hash"]):
        flash("Invalid username/email or password.", "error")
        return redirect(url_for("pages.auth_page"))

    session["user_id"] = user["id"]
    flash(f"Welcome back, {user['username']}!", "success")
    return redirect(url_for("pages.home"))


@auth_bp.route("/auth/logout", methods=["POST"])
def logout_form():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("pages.home"))


@auth_bp.route("/api/auth/register", methods=["POST"])
def api_register():
    data = request.get_json(silent=True) or {}
    try:
        username = validate_username(data.get("username", ""))
        email = validate_email(data.get("email", ""))
        password = validate_password(data.get("password", ""))
        pref_lang = validate_language(data.get("preferred_language", "English"))
        fav_genres = data.get("favorite_genres") or []

        if user_model.get_user_for_login(email) or user_model.get_user_for_login(username):
            return jsonify({"error": "Account already exists."}), 409

        uid = user_model.create_user(
            username=username,
            email=email,
            password=password,
            role="author",
            preferred_language=pref_lang,
            favorite_genres=fav_genres,
        )
        session["user_id"] = uid
        user = user_model.get_user_by_id(uid)
        return jsonify({"user": user}), 201
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@auth_bp.route("/api/auth/login", methods=["POST"])
def api_login():
    data = request.get_json(silent=True) or {}
    identifier = (data.get("identifier") or data.get("email") or "").strip()
    password = data.get("password") or ""
    user = user_model.get_user_for_login(identifier)
    if not user or not user_model.verify_password(password, user["password_hash"]):
        return jsonify({"error": "Invalid credentials."}), 401
    session["user_id"] = user["id"]
    safe_user = user_model.get_user_by_id(user["id"])
    return jsonify({"user": safe_user})


@auth_bp.route("/api/auth/logout", methods=["POST"])
def api_logout():
    session.clear()
    return jsonify({"ok": True})


@auth_bp.route("/api/auth/me", methods=["GET"])
@login_required
def api_me():
    return jsonify({"user": g.current_user})

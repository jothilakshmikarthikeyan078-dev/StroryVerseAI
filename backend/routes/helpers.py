"""Route authentication, RBAC, and session helper decorators."""
from __future__ import annotations

from functools import wraps
from typing import Any, Callable
from flask import flash, g, jsonify, redirect, request, session, url_for

from backend.models import user_model


def load_current_user() -> dict[str, Any] | None:
    uid = session.get("user_id")
    if not uid:
        g.current_user = None
        return None
    user = user_model.get_user_by_id(int(uid))
    if not user:
        session.clear()
        g.current_user = None
        return None
    g.current_user = user
    return user


def login_required(fn: Callable[..., Any]) -> Callable[..., Any]:
    @wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        user = getattr(g, "current_user", None) or load_current_user()
        if not user:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required."}), 401
            flash("Please sign in to access this page.", "warning")
            return redirect(url_for("pages.auth_page"))
        return fn(*args, **kwargs)

    return wrapper


def admin_required(fn: Callable[..., Any]) -> Callable[..., Any]:
    @wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        user = getattr(g, "current_user", None) or load_current_user()
        if not user:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required."}), 401
            return redirect(url_for("pages.auth_page"))
        if user.get("role") != "admin":
            if request.path.startswith("/api/"):
                return jsonify({"error": "Admin privileges required."}), 403
            flash("Admin privileges are required to view that page.", "error")
            return redirect(url_for("pages.home"))
        return fn(*args, **kwargs)

    return wrapper

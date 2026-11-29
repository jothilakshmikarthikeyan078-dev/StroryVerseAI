"""StoryVerse AI — Production-Ready Flask Application Factory."""
from __future__ import annotations

import logging
from pathlib import Path
import sys
from flask import Flask, jsonify, render_template, request, send_from_directory
from werkzeug.middleware.proxy_fix import ProxyFix

from backend.config import BASE_DIR, Config
from backend.database.connection import ping_database
from backend.routes.admin import admin_bp
from backend.routes.ai import ai_bp
from backend.routes.auth import auth_bp
from backend.routes.helpers import load_current_user
from backend.routes.pages import pages_bp
from backend.routes.stories import stories_bp
from backend.routes.user import user_bp
from backend.routes.writer import writer_bp
from backend.services.gemini_client import gemini_client


def _configure_logging(app: Flask) -> None:
    if not logging.getLogger().handlers:
        logging.basicConfig(
            stream=sys.stdout,
            level=logging.INFO,
            format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        )
    app.logger.setLevel(logging.INFO)


def create_app() -> Flask:
    app = Flask(
        __name__,
        template_folder=str(BASE_DIR / "templates"),
        static_folder=str(BASE_DIR / "static"),
    )
    app.config.from_object(Config)
    _configure_logging(app)

    # Respect reverse-proxy headers (HTTPS scheme, host, real client IP)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

    if Config.DEBUG:
        app.config["TEMPLATES_AUTO_RELOAD"] = True
        app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0

    if not Config.HAS_EXPLICIT_SECRET and not Config.DEBUG:
        app.logger.warning(
            "FLASK_SECRET_KEY is not set; using ephemeral secret key (sessions will reset across restarts)."
        )

    Path(Config.UPLOAD_FOLDER).mkdir(parents=True, exist_ok=True)
    Path(Config.FAISS_INDEX_DIR).mkdir(parents=True, exist_ok=True)

    @app.before_request
    def _attach_user() -> None:
        load_current_user()

    @app.context_processor
    def _inject_globals() -> dict:
        from flask import g

        return {
            "current_user": getattr(g, "current_user", None),
            "ai_live": gemini_client.is_live(),
        }

    @app.route("/frontend/<path:filename>")
    def serve_frontend(filename: str):
        return send_from_directory(str(BASE_DIR / "frontend"), filename)

    @app.route("/uploads/<path:filename>")
    def serve_upload(filename: str):
        return send_from_directory(Config.UPLOAD_FOLDER, filename)

    @app.route("/health")
    def health():
        return jsonify({"status": "ok", "ai_mode": "live" if gemini_client.is_live() else "demo"})

    @app.route("/healthz")
    def healthz():
        try:
            db_ok = ping_database()
        except Exception as exc:
            app.logger.error("Readiness DB check failed: %s", exc)
            return jsonify({"status": "error", "database": "unreachable"}), 503
        return jsonify(
            {
                "status": "ok" if db_ok else "error",
                "database": "connected" if db_ok else "error",
                "ai_mode": "live" if gemini_client.is_live() else "demo",
            }
        )

    app.register_blueprint(pages_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(stories_bp)
    app.register_blueprint(writer_bp)
    app.register_blueprint(user_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(ai_bp)

    @app.errorhandler(404)
    def not_found(_err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Resource not found."}), 404
        return (
            render_template(
                "discover.html",
                stories=[],
                genres=[],
                filters={"q": "", "author": "", "genre": "", "language": "", "sort": "trending"},
            ),
            404,
        )

    @app.errorhandler(413)
    def payload_too_large(_err):
        return jsonify({"error": "Uploaded file exceeds 5 MB limit."}), 413

    @app.errorhandler(500)
    def server_error(err):
        app.logger.exception("Unhandled server error: %s", err)
        if request.path.startswith("/api/"):
            return jsonify({"error": "Internal server error."}), 500
        return (
            render_template(
                "discover.html",
                stories=[],
                genres=[],
                filters={"q": "", "author": "", "genre": "", "language": "", "sort": "trending"},
            ),
            500,
        )

    return app

"""Server-rendered HTML page routes for StoryVerse AI."""
from __future__ import annotations

from flask import Blueprint, abort, g, render_template, request

from backend.models import interaction_model, story_model, user_model
from backend.routes.helpers import admin_required, login_required
from backend.tools import story_tools

pages_bp = Blueprint("pages", __name__)


@pages_bp.route("/")
def home():
    uid = g.current_user["id"] if g.current_user else None
    genres = story_model.list_genres()
    trending = story_model.search_stories(sort="trending", limit=6)
    latest = story_model.search_stories(sort="latest", limit=6)
    recommended = story_tools.recommend_stories(user_id=uid, limit=4)
    authors = user_model.list_popular_authors(limit=6)
    continue_reading = interaction_model.get_reading_history(uid, limit=4) if uid else []
    return render_template(
        "index.html",
        genres=genres,
        trending_stories=trending,
        latest_stories=latest,
        recommended_stories=recommended,
        popular_authors=authors,
        continue_reading=continue_reading,
    )


@pages_bp.route("/discover")
def discover():
    uid = g.current_user["id"] if g.current_user else None
    q = request.args.get("q", "").strip()
    author = request.args.get("author", "").strip()
    genre = request.args.get("genre", "").strip()
    language = request.args.get("language", "").strip()
    sort = request.args.get("sort", "trending").strip()

    if sort == "recommended":
        stories = story_tools.recommend_stories(user_id=uid, genre=genre or None, limit=24)
    else:
        stories = story_model.search_stories(
            query=q,
            genre=genre,
            language=language,
            author=author,
            sort=sort,
            limit=24,
        )

    genres = story_model.list_genres()
    return render_template(
        "discover.html",
        stories=stories,
        genres=genres,
        filters={"q": q, "author": author, "genre": genre, "language": language, "sort": sort},
    )


@pages_bp.route("/auth")
def auth_page():
    genres = story_model.list_genres()
    return render_template("auth.html", genres=genres)


@pages_bp.route("/stories/<int:story_id>")
def story_detail(story_id: int):
    story = story_model.get_story_by_id(story_id)
    if not story:
        abort(404)
    uid = g.current_user["id"] if g.current_user else None
    if story["status"] != "published" and (not g.current_user or (uid != story["author_id"] and g.current_user["role"] != "admin")):
        abort(404)

    story_model.increment_story_views(story_id)
    chapters = story_model.list_chapters(story_id)
    reviews = interaction_model.list_story_reviews(story_id)
    bookmarked = interaction_model.is_bookmarked(uid, story_id) if uid else False
    following = interaction_model.is_following(uid, story["author_id"]) if uid else False
    return render_template(
        "story_detail.html",
        story=story,
        chapters=chapters,
        reviews=reviews,
        is_bookmarked=bookmarked,
        is_following=following,
    )


@pages_bp.route("/stories/<int:story_id>/read/<int:chapter_id>")
def read_chapter(story_id: int, chapter_id: int):
    story = story_model.get_story_by_id(story_id)
    if not story:
        abort(404)
    uid = g.current_user["id"] if g.current_user else None
    if story["status"] != "published" and (not g.current_user or (uid != story["author_id"] and g.current_user["role"] != "admin")):
        abort(404)

    chapters = story_model.list_chapters(story_id)
    chapter = next((c for c in chapters if c["id"] == chapter_id), None)
    if not chapter:
        abort(404)

    idx = next((i for i, c in enumerate(chapters) if c["id"] == chapter_id), 0)
    prev_ch = chapters[idx - 1] if idx > 0 else None
    next_ch = chapters[idx + 1] if idx + 1 < len(chapters) else None

    if uid:
        interaction_model.upsert_reading_history(uid, story_id, chapter_id, 15)
    is_ch_bm = interaction_model.is_bookmarked(uid, story_id, chapter_id) if uid else False
    comments = interaction_model.list_chapter_comments(chapter_id)
    return render_template(
        "reader.html",
        story=story,
        chapter=chapter,
        chapters=chapters,
        prev_chapter=prev_ch,
        next_chapter=next_ch,
        is_chapter_bookmarked=is_ch_bm,
        comments=comments,
    )


@pages_bp.route("/writer")
@login_required
def writer_dashboard():
    uid = g.current_user["id"]
    my_stories = story_model.list_stories_by_author(uid, published_only=False)
    genres = story_model.list_genres()
    edit_id = request.args.get("edit", type=int)
    edit_story = None
    if edit_id:
        cand = story_model.get_story_by_id(edit_id)
        if cand and (cand["author_id"] == uid or g.current_user["role"] == "admin"):
            edit_story = cand
    return render_template(
        "writer.html",
        my_stories=my_stories,
        genres=genres,
        edit_story=edit_story,
    )


@pages_bp.route("/profile")
@login_required
def profile():
    uid = g.current_user["id"]
    prefs = user_model.get_user_preferences(uid)
    genres = story_model.list_genres()
    bookmarks = interaction_model.list_user_bookmarked_stories(uid)
    favorites = interaction_model.list_user_favorite_stories(uid)
    history = interaction_model.get_reading_history(uid, limit=12)
    published = story_model.list_stories_by_author(uid, published_only=True)
    followed = interaction_model.list_followed_authors(uid)
    return render_template(
        "profile.html",
        prefs=prefs,
        genres=genres,
        bookmarks=bookmarks,
        favorite_stories=favorites,
        history=history,
        published_stories=published,
        followed_authors=followed,
    )


@pages_bp.route("/admin")
@admin_required
def admin_dashboard():
    users = user_model.list_all_users()
    stories = story_model.search_stories(limit=100, include_drafts=True)
    reports = interaction_model.list_reports()
    genres = story_model.list_genres()
    return render_template(
        "admin.html",
        users=users,
        stories=stories,
        reports=reports,
        genres=genres,
    )

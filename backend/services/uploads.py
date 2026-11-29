"""Safe cover image upload handler with extension and content verification."""
from __future__ import annotations

from pathlib import Path
import uuid
from PIL import Image
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

from backend.config import Config

ALLOWED_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".svg"}


def save_cover_upload(file_storage: FileStorage | None) -> str | None:
    """Validate and save an uploaded cover image; returns public URL path or None."""
    if not file_storage or not file_storage.filename:
        return None

    original = secure_filename(file_storage.filename)
    ext = Path(original).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTS:
        raise ValueError("Unsupported cover image format. Use PNG, JPG, WEBP, or SVG.")

    upload_dir = Path(Config.UPLOAD_FOLDER)
    upload_dir.mkdir(parents=True, exist_ok=True)
    unique_name = f"cover_{uuid.uuid4().hex[:12]}{ext}"
    target = upload_dir / unique_name
    file_storage.save(target)

    if ext == ".svg":
        text = target.read_text(encoding="utf-8", errors="ignore").lower()
        if "<svg" not in text or "<script" in text:
            target.unlink(missing_ok=True)
            raise ValueError("Invalid or unsafe SVG cover file.")
    else:
        try:
            with Image.open(target) as img:
                img.verify()
        except Exception as exc:
            target.unlink(missing_ok=True)
            raise ValueError("Uploaded file is not a valid image.") from exc

    return f"/uploads/{unique_name}"

from pathlib import Path
from uuid import uuid4
import logging

import httpx

from fastapi import HTTPException, UploadFile, status

from app.config import settings

UPLOAD_ROOT = settings.UPLOAD_DIR / "images"
ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024
logger = logging.getLogger(__name__)


def save_supabase_image(saved_name: str, file_bytes: bytes, content_type: str) -> str:
    """Use the server key only here; never expose it in responses or logs."""
    key = settings.SUPABASE_STORAGE_KEY.get_secret_value().strip()
    headers = {"apikey": key, "Content-Type": content_type, "x-upsert": "false"}
    # New sb_secret keys use apikey; legacy service_role JWTs also use Bearer.
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {key}"
    object_path = f"{settings.SUPABASE_STORAGE_BUCKET}/images/{saved_name}"
    try:
        response = httpx.post(
            f"{settings.SUPABASE_URL}/storage/v1/object/{object_path}",
            content=file_bytes, headers=headers, timeout=20.0,
            follow_redirects=False,
        )
    except httpx.RequestError:
        logger.warning("Supabase image upload failed: network error")
        raise HTTPException(status_code=503, detail="image storage unavailable; please try again") from None
    if not response.is_success:
        logger.warning("Supabase image upload failed: HTTP %s", response.status_code)
        raise HTTPException(status_code=503, detail="image storage unavailable; please try again")
    return f"{settings.SUPABASE_URL}/storage/v1/object/public/{object_path}"


def save_upload_file(file: UploadFile) -> str:
    if file.filename is None or file.filename == "":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="invalid file")

    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="invalid file type")

    file_bytes = file.file.read(MAX_FILE_SIZE_BYTES + 1)
    if len(file_bytes) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="file too large")

    suffix = Path(file.filename).suffix.lower()
    allowed_suffixes = {
        "image/jpeg": {".jpg", ".jpeg"},
        "image/png": {".png"},
        "image/webp": {".webp"},
        "image/gif": {".gif"},
    }
    if suffix not in allowed_suffixes[file.content_type]:
        # StaticFiles infers its response type from the extension. Do not serve
        # an accepted image upload as HTML or another active document type.
        suffix = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/gif": ".gif"}[file.content_type]
    saved_name = f"{uuid4().hex}{suffix}"
    if settings.STORAGE_BACKEND == "supabase":
        return save_supabase_image(saved_name, file_bytes, file.content_type)

    UPLOAD_ROOT.mkdir(parents=True, exist_ok=True)
    final_path = UPLOAD_ROOT / saved_name
    final_path.write_bytes(file_bytes)

    return f"/uploads/images/{saved_name}"

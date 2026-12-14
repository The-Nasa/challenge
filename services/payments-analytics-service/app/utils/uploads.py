"""Secure image upload validator using magic bytes (PNG/JPEG/WEBP) and UUID filenames."""
from __future__ import annotations

import re
import uuid
from pathlib import Path

from app.config import MAX_UPLOAD_BYTES
from app.exceptions import BadRequestError, NotFoundError

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
JPEG_SIGNATURE = b"\xff\xd8\xff"
RIFF_SIGNATURE = b"RIFF"
WEBP_SIGNATURE = b"WEBP"

SAFE_FILENAME_RE = re.compile(r"^[0-9a-f]{32}\.(png|jpg|webp)$")

EXTENSION_TO_MEDIA_TYPE: dict[str, str] = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".webp": "image/webp",
}


def detect_image_extension(content: bytes) -> str:
    """Inspect magic bytes and return canonical extension (.png, .jpg, .webp) or raise 400."""
    if not content:
        raise BadRequestError("El archivo enviado está vacío")
    if len(content) > MAX_UPLOAD_BYTES:
        raise BadRequestError("El archivo supera el tamaño máximo permitido de 5 MB")

    if content.startswith(PNG_SIGNATURE):
        return ".png"
    if content.startswith(JPEG_SIGNATURE):
        return ".jpg"
    if len(content) >= 12 and content[:4] == RIFF_SIGNATURE and content[8:12] == WEBP_SIGNATURE:
        return ".webp"

    raise BadRequestError(
        "Formato de imagen inválido. Solo se permiten archivos PNG, JPEG o WEBP verificados"
    )


def save_validated_image(content: bytes, upload_dir: Path) -> str:
    """Validate magic bytes and size, persist under sanitized UUID filename, return filename."""
    ext = detect_image_extension(content)
    upload_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex}{ext}"
    target_path = (upload_dir / filename).resolve()
    if target_path.parent != upload_dir.resolve():
        raise BadRequestError("Ruta de archivo inválida")
    target_path.write_bytes(content)
    return filename


def resolve_media_file(filename: str, upload_dir: Path) -> tuple[Path, str]:
    """Safely resolve a stored media file preventing path traversal."""
    if not SAFE_FILENAME_RE.match(filename):
        raise NotFoundError("Archivo de imagen no encontrado")

    base_dir = upload_dir.resolve()
    candidate = (base_dir / filename).resolve()
    if candidate.parent != base_dir or not candidate.is_file():
        raise NotFoundError("Archivo de imagen no encontrado")

    media_type = EXTENSION_TO_MEDIA_TYPE.get(candidate.suffix.lower(), "application/octet-stream")
    return candidate, media_type


def resolve_logo_path_if_exists(logo_url: str | None, upload_dir: Path) -> Path | None:
    """Extract safe local filesystem path for platform logo if configured and readable."""
    if not logo_url:
        return None
    filename = logo_url.rsplit("/", 1)[-1]
    if not SAFE_FILENAME_RE.match(filename):
        return None
    candidate = (upload_dir.resolve() / filename).resolve()
    if candidate.parent == upload_dir.resolve() and candidate.is_file():
        return candidate
    return None

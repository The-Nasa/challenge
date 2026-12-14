"""Secure cover image validation (magic bytes + size) and storage helpers."""
from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from pathlib import Path

from app.exceptions import BadRequestError, NotFoundError

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
JPEG_MAGIC = b"\xff\xd8\xff"
WEBP_RIFF_MAGIC = b"RIFF"
WEBP_MARKER = b"WEBP"

SAFE_FILENAME_RE = re.compile(r"^[a-f0-9]{32}\.(png|jpg|webp)$")

EXTENSION_MEDIA_TYPES: dict[str, str] = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "webp": "image/webp",
}


@dataclass(frozen=True)
class ValidatedImage:
    """Result of magic-byte and size verification for an uploaded image."""

    data: bytes
    extension: str
    media_type: str


def detect_image_format(data: bytes) -> tuple[str, str]:
    """Inspect magic bytes and return (extension, media_type) or raise BadRequestError."""
    if data.startswith(PNG_MAGIC):
        return "png", "image/png"
    if data.startswith(JPEG_MAGIC):
        return "jpg", "image/jpeg"
    if len(data) >= 12 and data[:4] == WEBP_RIFF_MAGIC and data[8:12] == WEBP_MARKER:
        return "webp", "image/webp"
    raise BadRequestError(
        "Formato de imagen inválido; solo se permiten archivos PNG, JPEG o WEBP verificados"
    )


def validate_cover_image(data: bytes, max_size_bytes: int) -> ValidatedImage:
    """Validate non-empty payload, maximum size (<= 5 MB), and image magic bytes."""
    if not data:
        raise BadRequestError("El archivo de portada está vacío")
    if len(data) > max_size_bytes:
        max_mb = max_size_bytes // (1024 * 1024)
        raise BadRequestError(f"La imagen excede el tamaño máximo permitido de {max_mb} MB")
    extension, media_type = detect_image_format(data)
    return ValidatedImage(data=data, extension=extension, media_type=media_type)


def save_cover_image(data: bytes, upload_dir: Path, max_size_bytes: int) -> str:
    """Validate and persist a cover image with a sanitized UUID filename."""
    validated = validate_cover_image(data, max_size_bytes=max_size_bytes)
    upload_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex}.{validated.extension}"
    target = upload_dir / filename
    target.write_bytes(validated.data)
    return filename


def resolve_media_file(filename: str, upload_dir: Path) -> tuple[Path, str]:
    """Validate safe filename against traversal and return (file_path, media_type)."""
    match = SAFE_FILENAME_RE.match(filename)
    if not match:
        raise NotFoundError("Imagen de portada no encontrada")

    ext = match.group(1)
    base_dir = upload_dir.resolve()
    candidate = (base_dir / filename).resolve()

    if base_dir not in candidate.parents or not candidate.is_file():
        raise NotFoundError("Imagen de portada no encontrada")

    return candidate, EXTENSION_MEDIA_TYPES[ext]

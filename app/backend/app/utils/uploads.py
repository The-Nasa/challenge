from __future__ import annotations

import uuid
from pathlib import Path

from app.config import AppException

ALLOWED_IMAGE_TYPES: dict[str, tuple[str, str]] = {
    "image/jpeg": ("jpg", "image/jpeg"),
    "image/jpg": ("jpg", "image/jpeg"),
    "image/png": ("png", "image/png"),
    "image/webp": ("webp", "image/webp"),
}

EXT_TO_MEDIA_TYPE: dict[str, str] = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}


def _detect_magic_image_type(data: bytes) -> str | None:
    """Valida firma binaria real (magic bytes) para JPEG, PNG o WEBP."""
    if len(data) < 12:
        return None
    if data[:3] == b"\xff\xd8\xff":
        return "jpg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def validate_and_save_image(
    data: bytes,
    content_type: str | None,
    max_bytes: int,
    dest_dir: Path,
) -> str:
    """Valida MIME, tamaño y magic bytes; guarda con nombre UUID seguro."""
    if not data:
        raise AppException(400, "El archivo está vacío", code="INVALID_FILE")

    if len(data) > max_bytes:
        max_mb = max_bytes // (1024 * 1024)
        raise AppException(
            400,
            f"El archivo supera el tamaño máximo permitido de {max_mb} MB",
            code="FILE_TOO_LARGE",
        )

    ct = (content_type or "").lower().split(";")[0].strip()
    if ct not in ALLOWED_IMAGE_TYPES:
        raise AppException(
            400,
            "Tipo de archivo no permitido. Solo se aceptan imágenes JPG, PNG o WEBP",
            code="INVALID_FILE_TYPE",
        )

    detected_ext = _detect_magic_image_type(data)
    expected_ext = ALLOWED_IMAGE_TYPES[ct][0]
    if detected_ext is None or detected_ext != expected_ext:
        raise AppException(
            400,
            "El contenido del archivo no corresponde a una imagen válida JPG, PNG o WEBP",
            code="INVALID_IMAGE_CONTENT",
        )

    dest_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex}.{detected_ext}"
    file_path = dest_dir / filename
    file_path.write_bytes(data)
    return filename


def media_type_for_filename(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    return EXT_TO_MEDIA_TYPE.get(ext, "application/octet-stream")

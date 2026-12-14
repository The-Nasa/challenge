"""Media serving router for validated payment vouchers and producer logos."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse

from app.dependencies import get_upload_dir
from app.utils.uploads import resolve_media_file

router = APIRouter(prefix="/api/payments/media", tags=["Medios"])


@router.get("/{filename}", summary="Servir imagen de comprobante o logo comercial")
def serve_media(
    filename: str,
    upload_dir: Path = Depends(get_upload_dir),
) -> FileResponse:
    file_path, media_type = resolve_media_file(filename, upload_dir)
    return FileResponse(path=str(file_path), media_type=media_type)

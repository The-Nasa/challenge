from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.config import AppException, settings
from app.database import get_db, get_sqlite_db_path
from app.models import User
from app.security import require_admin
from app.services.audit_service import record_audit
from app.utils.backup import BACKUP_FILENAME_RE, list_backups, run_sqlite_backup

router = APIRouter(prefix="/api/v1/backups", tags=["Copias de Seguridad"])


@router.get("")
def api_list_backups(
    _admin: User = Depends(require_admin),
):
    return {
        "backup_enabled": settings.backup_enabled,
        "retention_days": settings.backup_retention_days,
        "backups": list_backups(settings.backups_dir),
    }


@router.post("/run", status_code=status.HTTP_201_CREATED)
def api_run_backup(
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    db_path = get_sqlite_db_path(db)
    if db_path is None or not db_path.exists():
        raise AppException(400, "No hay una base de datos SQLite en disco disponible para respaldar", code="BACKUP_UNAVAILABLE")

    info = run_sqlite_backup(db_path, settings.backups_dir, settings.backup_retention_days)
    record_audit(
        db=db,
        entity_type="backup",
        entity_id=None,
        action="BACKUP_RUN",
        user=admin,
        details=info,
    )
    db.commit()
    return info


@router.get("/{filename}/download")
def api_download_backup(
    filename: str,
    _admin: User = Depends(require_admin),
):
    if not BACKUP_FILENAME_RE.match(filename):
        raise AppException(400, "Nombre de archivo de respaldo inválido", code="INVALID_BACKUP_FILENAME")

    file_path = (settings.backups_dir / filename).resolve()
    base_dir = settings.backups_dir.resolve()
    if base_dir not in file_path.parents or not file_path.exists():
        raise AppException(404, "Archivo de respaldo no encontrado", code="BACKUP_NOT_FOUND")

    return Response(
        content=file_path.read_bytes(),
        media_type="application/x-sqlite3",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )

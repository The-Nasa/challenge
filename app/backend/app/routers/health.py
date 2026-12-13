from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.utils.time_utils import format_datetime_pe, now_utc

router = APIRouter(tags=["Salud"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    """Endpoint de salud sin autenticación (RNF Disponibilidad)."""
    try:
        db.execute(text("SELECT 1"))
        settings.data_dir.mkdir(parents=True, exist_ok=True)
    except Exception as exc:
        return JSONResponse(
            status_code=503,
            content={
                "status": "error",
                "database": "disconnected",
                "detail": str(exc),
                "timezone": settings.timezone,
                "server_time": format_datetime_pe(now_utc(), include_seconds=True),
                "version": settings.app_version,
            },
        )

    return {
        "status": "ok",
        "database": "connected",
        "timezone": settings.timezone,
        "server_time": format_datetime_pe(now_utc(), include_seconds=True),
        "version": settings.app_version,
    }

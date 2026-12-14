"""Platform/producer branding settings router (RF-31)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_settings_service
from app.schemas import PlatformSettingsOut, PlatformSettingsUpdate
from app.security import CurrentUser, require_roles
from app.services.settings_service import SettingsService

router = APIRouter(prefix="/api/payments/settings", tags=["Configuración"])


@router.get(
    "",
    response_model=PlatformSettingsOut,
    summary="Obtener datos comerciales de la productora/plataforma (RF-31)",
)
def get_platform_settings(
    db: Session = Depends(get_db),
    service: SettingsService = Depends(get_settings_service),
) -> PlatformSettingsOut:
    row = service.get_or_create_settings(db)
    return PlatformSettingsOut.model_validate(row)


@router.put(
    "",
    response_model=PlatformSettingsOut,
    summary="Actualizar datos comerciales de la productora (solo admin — RF-31)",
)
def update_platform_settings(
    payload: PlatformSettingsUpdate,
    db: Session = Depends(get_db),
    _current_user: CurrentUser = Depends(require_roles("admin")),
    service: SettingsService = Depends(get_settings_service),
) -> PlatformSettingsOut:
    row = service.update_settings(db, payload)
    return PlatformSettingsOut.model_validate(row)


@router.post(
    "/logo",
    response_model=PlatformSettingsOut,
    summary="Subir logo comercial PNG/JPEG/WEBP (solo admin — RF-31)",
)
async def upload_platform_logo(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    _current_user: CurrentUser = Depends(require_roles("admin")),
    service: SettingsService = Depends(get_settings_service),
) -> PlatformSettingsOut:
    content = await file.read()
    row = service.upload_logo(db, content)
    return PlatformSettingsOut.model_validate(row)

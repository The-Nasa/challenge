from __future__ import annotations

from fastapi import APIRouter, Depends, File, Response, UploadFile
from sqlalchemy.orm import Session

from app.config import AppException, settings
from app.database import get_db
from app.models import BusinessSettings, User
from app.schemas import BusinessSettingsUpdateRequest
from app.security import get_current_user, require_admin
from app.services.audit_service import get_or_create_business_settings, record_audit
from app.utils.time_utils import now_utc
from app.utils.uploads import media_type_for_filename, validate_and_save_image

router = APIRouter(prefix="/api/v1/business", tags=["Configuración del Negocio"])

MAX_LOGO_BYTES = 2 * 1024 * 1024  # 2 MB


def _serialize_business(biz: BusinessSettings, public_only: bool = False) -> dict:
    data = {
        "business_name": biz.business_name,
        "ruc": biz.ruc,
        "phone": biz.phone,
        "address": biz.address,
        "logo_url": "/api/v1/business/logo" if biz.logo_path else None,
    }
    if not public_only:
        data["default_non_delivery_policy"] = biz.default_non_delivery_policy
        data["updated_at"] = biz.updated_at.isoformat() if biz.updated_at else None
    return data


@router.get("/public")
def get_business_public(db: Session = Depends(get_db)):
    biz = get_or_create_business_settings(db)
    return _serialize_business(biz, public_only=True)


@router.get("/logo")
def get_business_logo(db: Session = Depends(get_db)):
    biz = get_or_create_business_settings(db)
    if not biz.logo_path:
        raise AppException(404, "No hay un logo configurado", code="LOGO_NOT_FOUND")

    file_path = (settings.logos_dir / biz.logo_path).resolve()
    base_dir = settings.logos_dir.resolve()
    if base_dir not in file_path.parents or not file_path.exists():
        raise AppException(404, "Archivo de logo no encontrado", code="LOGO_NOT_FOUND")

    return Response(content=file_path.read_bytes(), media_type=media_type_for_filename(file_path.name))


@router.get("")
def get_business(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    biz = get_or_create_business_settings(db)
    return _serialize_business(biz, public_only=False)


@router.put("")
def update_business(
    req: BusinessSettingsUpdateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    biz = get_or_create_business_settings(db)
    biz.business_name = req.business_name.strip()
    biz.ruc = req.ruc
    biz.phone = req.phone.strip()
    biz.address = req.address.strip()
    biz.default_non_delivery_policy = req.default_non_delivery_policy
    biz.updated_at = now_utc()

    record_audit(
        db=db,
        entity_type="business",
        entity_id=1,
        action="UPDATE",
        user=admin,
        details={
            "business_name": biz.business_name,
            "ruc": biz.ruc,
            "default_non_delivery_policy": biz.default_non_delivery_policy,
        },
    )
    db.commit()
    db.refresh(biz)
    return _serialize_business(biz, public_only=False)


@router.post("/logo")
async def upload_business_logo(
    file: UploadFile = File(...),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    biz = get_or_create_business_settings(db)
    data = await file.read()
    filename = validate_and_save_image(
        data=data,
        content_type=file.content_type,
        max_bytes=MAX_LOGO_BYTES,
        dest_dir=settings.logos_dir,
    )

    if biz.logo_path:
        old_file = settings.logos_dir / biz.logo_path
        if old_file.exists():
            try:
                old_file.unlink()
            except OSError:
                pass

    biz.logo_path = filename
    biz.updated_at = now_utc()
    record_audit(
        db=db,
        entity_type="business",
        entity_id=1,
        action="UPDATE",
        user=admin,
        details={"logo_uploaded": filename},
    )
    db.commit()
    return {"logo_url": "/api/v1/business/logo"}

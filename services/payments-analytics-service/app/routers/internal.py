"""Internal service-to-service endpoints protected strictly by X-Internal-Token."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_coupon_service, get_settings_service
from app.schemas import CouponValidateRequest, CouponValidationResponse, PlatformSettingsOut
from app.security import verify_internal_token
from app.services.coupon_service import CouponService
from app.services.settings_service import SettingsService

router = APIRouter(
    prefix="/api/payments/internal",
    tags=["Interno"],
    dependencies=[Depends(verify_internal_token)],
)


@router.post(
    "/coupons/preview",
    response_model=CouponValidationResponse,
    summary="Validación interna de cupón al crear una orden en tickets-service",
)
def preview_coupon_internal(
    payload: CouponValidateRequest,
    db: Session = Depends(get_db),
    service: CouponService = Depends(get_coupon_service),
) -> CouponValidationResponse:
    _coupon, validation, _reason = service.evaluate_coupon(
        db,
        code=payload.code,
        subtotal=payload.subtotal,
        event_id=payload.event_id,
    )
    return validation


@router.get(
    "/settings",
    response_model=PlatformSettingsOut,
    summary="Lectura interna de configuración comercial para generación de PDFs en tickets-service",
)
def get_settings_internal(
    db: Session = Depends(get_db),
    service: SettingsService = Depends(get_settings_service),
) -> PlatformSettingsOut:
    row = service.get_or_create_settings(db)
    return PlatformSettingsOut.model_validate(row)

"""Promotional coupon CRUD and validation router (RF-27)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_coupon_service
from app.schemas import (
    CouponCreateRequest,
    CouponOut,
    CouponUpdateRequest,
    CouponValidateRequest,
    CouponValidationResponse,
)
from app.security import CurrentUser, get_current_user, require_roles
from app.services.coupon_service import CouponService

router = APIRouter(prefix="/api/payments/coupons", tags=["Cupones"])


@router.get(
    "",
    response_model=list[CouponOut],
    summary="Listar cupones promocionales (admin, organizador — RF-27)",
)
def list_coupons(
    db: Session = Depends(get_db),
    _current_user: CurrentUser = Depends(require_roles("admin", "organizador")),
    service: CouponService = Depends(get_coupon_service),
) -> list[CouponOut]:
    coupons = service.list_coupons(db)
    return [CouponOut.model_validate(c) for c in coupons]


@router.post(
    "",
    response_model=CouponOut,
    status_code=status.HTTP_201_CREATED,
    summary="Crear cupón de descuento (admin, organizador — RF-27)",
)
def create_coupon(
    payload: CouponCreateRequest,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles("admin", "organizador")),
    service: CouponService = Depends(get_coupon_service),
) -> CouponOut:
    coupon = service.create_coupon(db, payload, created_by_user_id=current_user.id)
    return CouponOut.model_validate(coupon)


@router.post(
    "/validate",
    response_model=CouponValidationResponse,
    summary="Validar cupón promocional antes de pagar (RF-27)",
)
def validate_coupon(
    payload: CouponValidateRequest,
    db: Session = Depends(get_db),
    _current_user: CurrentUser = Depends(get_current_user),
    service: CouponService = Depends(get_coupon_service),
) -> CouponValidationResponse:
    _coupon, validation, _reason = service.evaluate_coupon(
        db,
        code=payload.code,
        subtotal=payload.subtotal,
        event_id=payload.event_id,
    )
    return validation


@router.patch(
    "/{coupon_id}",
    response_model=CouponOut,
    summary="Editar o activar/desactivar cupón (admin, organizador — RF-27)",
)
def update_coupon(
    coupon_id: int,
    payload: CouponUpdateRequest,
    db: Session = Depends(get_db),
    _current_user: CurrentUser = Depends(require_roles("admin", "organizador")),
    service: CouponService = Depends(get_coupon_service),
) -> CouponOut:
    coupon = service.update_coupon(db, coupon_id, payload)
    return CouponOut.model_validate(coupon)

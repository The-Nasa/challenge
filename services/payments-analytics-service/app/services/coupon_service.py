"""Coupon domain service: CRUD, discount calculation strategies, validation, and atomic consumption (RF-27, BR-06)."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import COUPON_TYPE_FIXED, COUPON_TYPE_PERCENTAGE
from app.exceptions import BadRequestError, ConflictError, NotFoundError
from app.models import Coupon
from app.schemas import (
    CouponCreateRequest,
    CouponUpdateRequest,
    CouponValidationResponse,
)
from app.utils.time_utils import ensure_utc, now_lima, to_decimal


def calculate_discount(discount_type: str, discount_value: Decimal, subtotal: Decimal) -> Decimal:
    """Pure discount calculator supporting percentage and fixed S/ coupons."""
    subtotal_dec = to_decimal(subtotal)
    value_dec = to_decimal(discount_value)
    if subtotal_dec <= Decimal("0.00"):
        return Decimal("0.00")
    if discount_type == COUPON_TYPE_PERCENTAGE:
        raw = subtotal_dec * value_dec / Decimal("100")
        return min(subtotal_dec, to_decimal(raw))
    if discount_type == COUPON_TYPE_FIXED:
        return min(subtotal_dec, value_dec)
    raise BadRequestError(f"Tipo de descuento no soportado: {discount_type}")


class CouponService:
    """Encapsulates coupon lifecycle while preserving immutability of already-paid orders (BR-06)."""

    def list_coupons(self, db: Session) -> list[Coupon]:
        stmt = select(Coupon).order_by(Coupon.created_at.desc(), Coupon.id.desc())
        return list(db.scalars(stmt).all())

    def create_coupon(
        self,
        db: Session,
        payload: CouponCreateRequest,
        created_by_user_id: int,
    ) -> Coupon:
        existing = db.scalar(select(Coupon).where(Coupon.code == payload.code))
        if existing is not None:
            raise ConflictError(f"El código de cupón '{payload.code}' ya existe")

        coupon = Coupon(
            code=payload.code,
            discount_type=payload.discount_type,
            discount_value=to_decimal(payload.discount_value),
            valid_from=payload.valid_from,
            valid_until=payload.valid_until,
            max_uses=payload.max_uses,
            current_uses=0,
            event_id=payload.event_id,
            is_active=payload.is_active,
            created_by_user_id=created_by_user_id,
            created_at=now_lima(),
        )
        db.add(coupon)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise ConflictError(f"El código de cupón '{payload.code}' ya existe") from exc
        db.refresh(coupon)
        return coupon

    def update_coupon(
        self,
        db: Session,
        coupon_id: int,
        payload: CouponUpdateRequest,
    ) -> Coupon:
        coupon = db.get(Coupon, coupon_id)
        if coupon is None:
            raise NotFoundError("Cupón no encontrado")

        if payload.discount_value is not None:
            new_val = to_decimal(payload.discount_value)
            if coupon.discount_type == COUPON_TYPE_PERCENTAGE and (
                new_val < Decimal("1") or new_val > Decimal("100")
            ):
                raise BadRequestError("El descuento porcentual debe estar entre 1 y 100")
            coupon.discount_value = new_val

        if payload.valid_until is not None:
            if ensure_utc(payload.valid_until) <= ensure_utc(coupon.valid_from):
                raise BadRequestError(
                    "La fecha de fin de vigencia debe ser posterior a la fecha de inicio"
                )
            coupon.valid_until = payload.valid_until

        if payload.max_uses is not None:
            if payload.max_uses < coupon.current_uses:
                raise BadRequestError(
                    f"El límite máximo de usos ({payload.max_uses}) no puede ser menor a los usos ya consumidos ({coupon.current_uses})"
                )
            coupon.max_uses = payload.max_uses

        if payload.is_active is not None:
            coupon.is_active = payload.is_active

        # Note: Editing/deactivating a coupon NEVER mutates existing rows in payments (BR-06).
        db.commit()
        db.refresh(coupon)
        return coupon

    def evaluate_coupon(
        self,
        db: Session,
        *,
        code: str,
        subtotal: Decimal,
        event_id: Optional[int] = None,
        now: Optional[datetime] = None,
    ) -> tuple[Optional[Coupon], CouponValidationResponse, Optional[str]]:
        """Evaluate coupon validity and compute discount without consuming uses."""
        normalized = code.strip().upper()
        subtotal_dec = to_decimal(subtotal)
        current_utc = ensure_utc(now or now_lima())

        coupon = db.scalar(select(Coupon).where(Coupon.code == normalized))
        if coupon is None:
            return (
                None,
                CouponValidationResponse(
                    valid=False,
                    code=normalized,
                    subtotal=float(subtotal_dec),
                    discount_amount=0.0,
                    final_amount=float(subtotal_dec),
                    message="El código de cupón no existe",
                ),
                "not_found",
            )

        if not coupon.is_active:
            return (
                coupon,
                CouponValidationResponse(
                    valid=False,
                    code=coupon.code,
                    discount_type=coupon.discount_type,
                    discount_value=float(coupon.discount_value),
                    subtotal=float(subtotal_dec),
                    discount_amount=0.0,
                    final_amount=float(subtotal_dec),
                    message="El cupón se encuentra desactivado",
                ),
                "inactive",
            )

        if current_utc < ensure_utc(coupon.valid_from) or current_utc > ensure_utc(coupon.valid_until):
            return (
                coupon,
                CouponValidationResponse(
                    valid=False,
                    code=coupon.code,
                    discount_type=coupon.discount_type,
                    discount_value=float(coupon.discount_value),
                    subtotal=float(subtotal_dec),
                    discount_amount=0.0,
                    final_amount=float(subtotal_dec),
                    message="El cupón está fuera de su periodo de vigencia",
                ),
                "expired",
            )

        if coupon.event_id is not None and event_id != coupon.event_id:
            return (
                coupon,
                CouponValidationResponse(
                    valid=False,
                    code=coupon.code,
                    discount_type=coupon.discount_type,
                    discount_value=float(coupon.discount_value),
                    subtotal=float(subtotal_dec),
                    discount_amount=0.0,
                    final_amount=float(subtotal_dec),
                    message="El cupón no aplica para el evento seleccionado",
                ),
                "wrong_event",
            )

        if coupon.current_uses >= coupon.max_uses:
            return (
                coupon,
                CouponValidationResponse(
                    valid=False,
                    code=coupon.code,
                    discount_type=coupon.discount_type,
                    discount_value=float(coupon.discount_value),
                    subtotal=float(subtotal_dec),
                    discount_amount=0.0,
                    final_amount=float(subtotal_dec),
                    message="El cupón alcanzó su límite máximo de usos",
                ),
                "exhausted",
            )

        discount_amount = calculate_discount(
            coupon.discount_type,
            to_decimal(coupon.discount_value),
            subtotal_dec,
        )
        final_amount = to_decimal(subtotal_dec - discount_amount)

        return (
            coupon,
            CouponValidationResponse(
                valid=True,
                code=coupon.code,
                discount_type=coupon.discount_type,
                discount_value=float(coupon.discount_value),
                subtotal=float(subtotal_dec),
                discount_amount=float(discount_amount),
                final_amount=float(final_amount),
                message="Cupón válido aplicado",
            ),
            None,
        )

    def consume_coupon_atomically(self, db: Session, coupon_id: int) -> None:
        """Atomically increment current_uses ensuring current_uses < max_uses."""
        stmt = (
            update(Coupon)
            .where(
                Coupon.id == coupon_id,
                Coupon.is_active.is_(True),
                Coupon.current_uses < Coupon.max_uses,
            )
            .values(current_uses=Coupon.current_uses + 1)
        )
        result = db.execute(stmt)
        if result.rowcount == 0:
            raise ConflictError("El cupón alcanzó su límite máximo de usos o fue desactivado")

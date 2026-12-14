"""Payment, voucher, PDF receipt, and refund domain service (RF-23..RF-26, BR-05)."""
from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clients.protocols import AuthGateway, TicketsGateway
from app.config import (
    PAYMENT_STATUS_CONFIRMED,
    PAYMENT_STATUS_REFUNDED,
    RECEIPT_SERIES_PREFIX,
)
from app.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.models import Payment, Refund
from app.schemas import (
    PaymentConfirmResponse,
    PaymentCreateRequest,
    PaymentOut,
    RefundExecutionResponse,
    RefundOut,
    RefundRequest,
)
from app.security import CurrentUser
from app.services.coupon_service import CouponService
from app.services.settings_service import SettingsService
from app.utils.pdf_utils import generate_receipt_pdf
from app.utils.time_utils import ensure_lima, ensure_utc, now_lima, to_decimal
from app.utils.uploads import save_validated_image


class PaymentService:
    """Orchestrates exact payment confirmation, voucher uploads, PDF receipts, and refunds."""

    def __init__(
        self,
        *,
        tickets_client: TicketsGateway,
        auth_client: AuthGateway,
        coupon_service: CouponService,
        settings_service: SettingsService,
        upload_dir: Path,
    ) -> None:
        self.tickets_client = tickets_client
        self.auth_client = auth_client
        self.coupon_service = coupon_service
        self.settings_service = settings_service
        self.upload_dir = upload_dir

    def create_payment(
        self,
        db: Session,
        payload: PaymentCreateRequest,
        current_user: CurrentUser,
    ) -> PaymentConfirmResponse:
        order = self.tickets_client.get_order(payload.order_id)

        buyer_user_id = int(order["buyer_user_id"])
        if current_user.role == "comprador" and buyer_user_id != current_user.id:
            raise ForbiddenError("No tiene permisos para registrar un pago sobre una orden ajena")

        order_status = str(order.get("status", ""))
        if order_status != "pendiente_pago":
            raise ConflictError(
                f"La orden no está pendiente de pago (estado actual: {order_status})"
            )

        expires_raw = order.get("expires_at")
        if expires_raw:
            expires_dt = _parse_iso_datetime(expires_raw)
            if ensure_utc(expires_dt) <= ensure_utc(now_lima()):
                raise ConflictError("La reserva de la orden ha expirado")

        existing_payment = db.scalar(select(Payment).where(Payment.order_id == payload.order_id))
        if existing_payment is not None:
            raise ConflictError("Esta orden ya tiene un pago registrado")

        subtotal = to_decimal(order["subtotal_amount"])
        effective_coupon_code = payload.coupon_code or (
            str(order["coupon_code"]).strip().upper() if order.get("coupon_code") else None
        )

        coupon_to_consume = None
        discount_amount = Decimal("0.00")
        expected_amount = subtotal

        if effective_coupon_code:
            coupon, validation, failure_code = self.coupon_service.evaluate_coupon(
                db,
                code=effective_coupon_code,
                subtotal=subtotal,
                event_id=int(order["event_id"]),
            )
            if not validation.valid:
                if failure_code == "exhausted":
                    raise ConflictError(validation.message)
                raise BadRequestError(validation.message)
            coupon_to_consume = coupon
            discount_amount = to_decimal(validation.discount_amount)
            expected_amount = to_decimal(validation.final_amount)

        paid_amount = to_decimal(payload.amount)
        if paid_amount != expected_amount:
            raise BadRequestError(
                f"El monto ingresado (S/ {paid_amount:.2f}) no coincide con el total exacto de la orden (S/ {expected_amount:.2f})"
            )

        timestamp = now_lima()
        temp_receipt = f"TMP-{uuid.uuid4().hex[:16]}"

        try:
            if coupon_to_consume is not None:
                self.coupon_service.consume_coupon_atomically(db, coupon_to_consume.id)

            payment = Payment(
                receipt_number=temp_receipt,
                order_id=payload.order_id,
                order_code=str(order["order_code"]),
                buyer_user_id=buyer_user_id,
                buyer_name=str(order.get("buyer_name") or current_user.full_name or "Comprador"),
                buyer_email=str(order.get("buyer_email") or current_user.email or ""),
                event_id=int(order["event_id"]),
                organizer_id=int(order.get("organizer_id", 0)),
                event_title=str(order["event_title"]),
                zone_name=str(order["zone_name"]),
                quantity=int(order["quantity"]),
                subtotal_amount=subtotal,
                coupon_code=effective_coupon_code,
                discount_amount=discount_amount,
                amount=paid_amount,
                payment_method=payload.payment_method,
                operation_number=payload.operation_number,
                voucher_url=None,
                status=PAYMENT_STATUS_CONFIRMED,
                paid_at=timestamp,
                created_at=timestamp,
            )
            db.add(payment)
            db.flush()
            payment.receipt_number = f"{RECEIPT_SERIES_PREFIX}-{payment.id:06d}"
            db.flush()

            confirmed_order = self.tickets_client.confirm_payment(
                payload.order_id,
                payment_id=payment.id,
                paid_amount=float(paid_amount),
                coupon_code=effective_coupon_code,
                discount_amount=float(discount_amount),
            )
            db.commit()
            db.refresh(payment)
        except Exception:
            db.rollback()
            raise

        self.auth_client.post_audit_log(
            actor_user_id=current_user.id,
            actor_email=current_user.email,
            actor_role=current_user.role,
            action="PAYMENT_CONFIRMED",
            entity_type="payment",
            entity_id=str(payment.id),
            details=(
                f"Boleta {payment.receipt_number} | Orden {payment.order_code} | "
                f"Método {payment.payment_method} | Monto S/ {payment.amount:.2f}"
            ),
        )

        tickets = confirmed_order.get("tickets", []) if isinstance(confirmed_order, dict) else []
        return PaymentConfirmResponse(
            payment=PaymentOut.model_validate(payment),
            tickets=tickets,
        )

    def list_payments(
        self,
        db: Session,
        current_user: CurrentUser,
        *,
        event_id: Optional[int] = None,
        status: Optional[str] = None,
        payment_method: Optional[str] = None,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
    ) -> list[Payment]:
        stmt = select(Payment)

        if current_user.role == "comprador":
            stmt = stmt.where(Payment.buyer_user_id == current_user.id)
        elif current_user.role == "organizador":
            stmt = stmt.where(Payment.organizer_id == current_user.id)

        if event_id is not None:
            stmt = stmt.where(Payment.event_id == event_id)
        if status is not None:
            stmt = stmt.where(Payment.status == status)
        if payment_method is not None:
            stmt = stmt.where(Payment.payment_method == payment_method)

        stmt = stmt.order_by(Payment.paid_at.desc(), Payment.id.desc())
        payments = list(db.scalars(stmt).all())

        if date_from is not None or date_to is not None:
            payments = [
                p for p in payments if _date_in_range(ensure_lima(p.paid_at).date(), date_from, date_to)
            ]
        return payments

    def get_payment(self, db: Session, payment_id: int, current_user: CurrentUser) -> Payment:
        payment = db.get(Payment, payment_id)
        if payment is None:
            raise NotFoundError("Pago no encontrado")
        self._assert_read_access(payment, current_user)
        return payment

    def upload_voucher(
        self,
        db: Session,
        payment_id: int,
        content: bytes,
        current_user: CurrentUser,
    ) -> Payment:
        payment = db.get(Payment, payment_id)
        if payment is None:
            raise NotFoundError("Pago no encontrado")

        if current_user.role != "admin" and payment.buyer_user_id != current_user.id:
            raise ForbiddenError("Solo el comprador propietario o un administrador puede adjuntar el comprobante")

        filename = save_validated_image(content, self.upload_dir)
        payment.voucher_url = f"/api/payments/media/{filename}"
        db.commit()
        db.refresh(payment)
        return payment

    def build_receipt_pdf(
        self,
        db: Session,
        payment_id: int,
        current_user: CurrentUser,
    ) -> tuple[Payment, bytes]:
        payment = self.get_payment(db, payment_id, current_user)
        platform_settings = self.settings_service.get_or_create_settings(db)
        logo_path = self.settings_service.get_logo_path(platform_settings)
        pdf_bytes = generate_receipt_pdf(payment, platform_settings, logo_path=logo_path)
        return payment, pdf_bytes

    def refund_payment(
        self,
        db: Session,
        payment_id: int,
        payload: RefundRequest,
        current_user: CurrentUser,
    ) -> RefundExecutionResponse:
        payment = db.get(Payment, payment_id)
        if payment is None:
            raise NotFoundError("Pago no encontrado")

        if payment.status != PAYMENT_STATUS_CONFIRMED:
            raise ConflictError("El pago ya se encuentra reembolsado")

        tickets_result = self.tickets_client.refund_order(
            payment.order_id,
            reason=payload.reason,
            refunded_by_user_id=current_user.id,
        )

        capacity_released = bool(tickets_result.get("capacity_released", True))
        invalidated_count = int(tickets_result.get("invalidated_tickets_count", payment.quantity))
        refunded_at = now_lima()

        payment.status = PAYMENT_STATUS_REFUNDED
        refund = Refund(
            payment_id=payment.id,
            order_id=payment.order_id,
            amount=to_decimal(payment.amount),
            reason=payload.reason,
            refunded_by_user_id=current_user.id,
            refunded_by_name=current_user.full_name or current_user.email or "Administrador",
            capacity_released=capacity_released,
            refunded_at=refunded_at,
        )
        db.add(refund)
        db.commit()
        db.refresh(payment)
        db.refresh(refund)

        self.auth_client.post_audit_log(
            actor_user_id=current_user.id,
            actor_email=current_user.email,
            actor_role=current_user.role,
            action="PAYMENT_REFUNDED",
            entity_type="payment",
            entity_id=str(payment.id),
            details=(
                f"Boleta {payment.receipt_number} | Orden {payment.order_code} | "
                f"Monto S/ {payment.amount:.2f} | Motivo: {payload.reason}"
            ),
        )

        return RefundExecutionResponse(
            payment=PaymentOut.model_validate(payment),
            refund=RefundOut.model_validate(refund),
            invalidated_tickets_count=invalidated_count,
            capacity_released=capacity_released,
            message="Reembolso ejecutado correctamente",
        )

    @staticmethod
    def _assert_read_access(payment: Payment, current_user: CurrentUser) -> None:
        if current_user.role == "admin":
            return
        if current_user.role == "comprador" and payment.buyer_user_id == current_user.id:
            return
        if current_user.role == "organizador" and (
            payment.organizer_id == current_user.id or payment.buyer_user_id == current_user.id
        ):
            return
        raise ForbiddenError("No tiene permisos para ver este pago")


def _parse_iso_datetime(value: object) -> datetime:
    if isinstance(value, datetime):
        return value
    text = str(value).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    return datetime.fromisoformat(text)


def _date_in_range(target: date, date_from: Optional[date], date_to: Optional[date]) -> bool:
    if date_from is not None and target < date_from:
        return False
    if date_to is not None and target > date_to:
        return False
    return True

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import AppException
from app.models import Client, Payment, Subscription, User
from app.schemas import PaymentCreateRequest
from app.services.audit_service import get_or_create_business_settings, record_audit
from app.services.subscription_service import (
    LIVE_SUBSCRIPTION_STATUSES,
    calculate_pending_balance,
    get_client_moroso_info,
    sync_single_subscription_status,
    sync_subscription_statuses,
)
from app.utils.time_utils import decimal_to_float, format_date_pe, now_utc, to_decimal, today_lima
from app.utils.whatsapp import build_whatsapp_collection_url


def serialize_payment(payment: Payment, db: Optional[Session] = None) -> dict[str, Any]:
    client = payment.client or (db.get(Client, payment.client_id) if db else None)
    sub = payment.subscription or (
        db.get(Subscription, payment.subscription_id) if (db and payment.subscription_id) else None
    )
    voided_by_user = payment.voided_by_user or (
        db.get(User, payment.voided_by) if (db and payment.voided_by) else None
    )
    return {
        "id": payment.id,
        "receipt_number": payment.receipt_number,
        "client_id": payment.client_id,
        "client_name": client.full_name if client else "",
        "client_dni": client.dni if client else "",
        "subscription_id": payment.subscription_id,
        "plan_name": sub.plan_name_snapshot if sub else None,
        "amount": decimal_to_float(payment.amount),
        "applied_amount": decimal_to_float(payment.applied_amount),
        "credit_generated": decimal_to_float(payment.credit_generated),
        "payment_date": payment.payment_date.isoformat(),
        "payment_date_formatted": format_date_pe(payment.payment_date),
        "method": payment.method,
        "is_internal": payment.is_internal,
        "operation_number": payment.operation_number,
        "has_voucher": bool(payment.voucher_path),
        "voucher_url": f"/api/v1/payments/{payment.id}/voucher" if payment.voucher_path else None,
        "notes": payment.notes,
        "is_voided": payment.is_voided,
        "void_reason": payment.void_reason,
        "voided_by": payment.voided_by,
        "voided_by_email": voided_by_user.email if voided_by_user else None,
        "voided_at": payment.voided_at.isoformat() if payment.voided_at else None,
        "created_by": payment.created_by,
        "created_at": payment.created_at.isoformat() if payment.created_at else None,
    }


def create_payment(
    db: Session,
    req: PaymentCreateRequest,
    user: User,
    reference_date: Optional[date] = None,
) -> dict[str, Any]:
    """Registra un pago real aplicando Reglas 3, 5 y activación automática RF-25."""
    today = reference_date or today_lima()
    sync_subscription_statuses(db, today)

    client = db.get(Client, req.client_id)
    if client is None:
        raise AppException(404, "Cliente no encontrado", code="CLIENT_NOT_FOUND")

    target_sub: Optional[Subscription] = None
    if req.subscription_id is not None:
        target_sub = db.get(Subscription, req.subscription_id)
        if target_sub is None or target_sub.client_id != client.id:
            raise AppException(404, "Suscripción no encontrada para este cliente", code="SUBSCRIPTION_NOT_FOUND")
        if target_sub.status == "cancelada":
            raise AppException(400, "No se puede registrar un pago sobre una suscripción cancelada", code="SUBSCRIPTION_CANCELLED")
    else:
        # Buscar suscripción viva del cliente con deuda pendiente; si no, alguna no cancelada con deuda
        live_subs = db.scalars(
            select(Subscription)
            .where(
                Subscription.client_id == client.id,
                Subscription.status.in_(LIVE_SUBSCRIPTION_STATUSES),
            )
            .order_by(Subscription.id.desc())
        ).all()
        for s in live_subs:
            if calculate_pending_balance(db, s) > Decimal("0.00"):
                target_sub = s
                break
        if target_sub is None:
            other_subs = db.scalars(
                select(Subscription)
                .where(
                    Subscription.client_id == client.id,
                    Subscription.status != "cancelada",
                )
                .order_by(Subscription.id.desc())
            ).all()
            for s in other_subs:
                if calculate_pending_balance(db, s) > Decimal("0.00"):
                    target_sub = s
                    break

    amount = to_decimal(req.amount)
    if target_sub is not None:
        pending_before = calculate_pending_balance(db, target_sub)
        if pending_before > Decimal("0.00"):
            applied_amount = min(amount, pending_before)
            credit_generated = to_decimal(amount - applied_amount)
        else:
            # La suscripción ya estaba pagada al 100%; el total pasa a saldo a favor
            applied_amount = Decimal("0.00")
            credit_generated = amount
    else:
        applied_amount = Decimal("0.00")
        credit_generated = amount

    if credit_generated > Decimal("0.00"):
        client.credit_balance = to_decimal(to_decimal(client.credit_balance) + credit_generated)
        client.updated_at = now_utc()

    payment_date = req.payment_date or today
    payment = Payment(
        receipt_number=f"TMP-{uuid.uuid4().hex[:12]}",
        client_id=client.id,
        subscription_id=target_sub.id if target_sub is not None else None,
        amount=amount,
        applied_amount=applied_amount,
        credit_generated=credit_generated,
        payment_date=payment_date,
        method=req.method,
        is_internal=False,
        operation_number=req.operation_number.strip(),
        voucher_path=None,
        notes=req.notes.strip(),
        is_voided=False,
        created_by=user.id,
        created_at=now_utc(),
    )
    db.add(payment)
    db.flush()
    payment.receipt_number = f"REC-{payment.id:06d}"

    sub_status: Optional[str] = None
    sub_pending = Decimal("0.00")
    if target_sub is not None:
        sub_status = sync_single_subscription_status(db, target_sub, today)
        sub_pending = calculate_pending_balance(db, target_sub)

    record_audit(
        db=db,
        entity_type="payment",
        entity_id=payment.id,
        action="CREATE",
        user=user,
        details={
            "receipt_number": payment.receipt_number,
            "client_id": client.id,
            "subscription_id": payment.subscription_id,
            "amount": str(amount),
            "applied_amount": str(applied_amount),
            "credit_generated": str(credit_generated),
            "method": payment.method,
            "subscription_status": sub_status,
            "subscription_pending_balance": str(sub_pending),
        },
    )
    db.commit()
    db.refresh(payment)
    db.refresh(client)

    return {
        "payment": serialize_payment(payment, db),
        "subscription_status": sub_status,
        "subscription_pending_balance": decimal_to_float(sub_pending),
        "client_credit_balance": decimal_to_float(client.credit_balance),
    }


def void_payment(
    db: Session,
    payment_id: int,
    void_reason: str,
    user: User,
    reference_date: Optional[date] = None,
) -> dict[str, Any]:
    """Anula un pago con motivo obligatorio y revierte saldo/estado (RF-26, Regla 4)."""
    today = reference_date or today_lima()
    payment = db.get(Payment, payment_id)
    if payment is None:
        raise AppException(404, "Pago no encontrado", code="PAYMENT_NOT_FOUND")
    if payment.is_voided:
        raise AppException(400, "Este pago ya se encuentra anulado", code="ALREADY_VOIDED")
    if payment.is_internal:
        raise AppException(400, "No se pueden anular pagos internos de saldo a favor o prorrateo", code="INTERNAL_PAYMENT")

    reason = void_reason.strip()
    if len(reason) < 3:
        raise AppException(400, "El motivo de anulación es obligatorio (mínimo 3 caracteres)", code="VOID_REASON_REQUIRED")

    client = db.get(Client, payment.client_id)
    credit_gen = to_decimal(payment.credit_generated)
    if credit_gen > Decimal("0.00"):
        current_credit = to_decimal(client.credit_balance)
        if current_credit < credit_gen:
            raise AppException(
                409,
                "El saldo a favor generado por este pago ya fue utilizado en otra suscripción",
                code="CREDIT_ALREADY_CONSUMED",
            )
        client.credit_balance = to_decimal(current_credit - credit_gen)
        client.updated_at = now_utc()

    payment.is_voided = True
    payment.void_reason = reason
    payment.voided_by = user.id
    payment.voided_at = now_utc()
    db.flush()

    sub_status: Optional[str] = None
    sub_pending = Decimal("0.00")
    if payment.subscription_id is not None:
        sub = db.get(Subscription, payment.subscription_id)
        if sub is not None:
            sub_status = sync_single_subscription_status(db, sub, today)
            sub_pending = calculate_pending_balance(db, sub)

    record_audit(
        db=db,
        entity_type="payment",
        entity_id=payment.id,
        action="VOID",
        user=user,
        details={
            "receipt_number": payment.receipt_number,
            "amount": str(payment.amount),
            "void_reason": reason,
            "subscription_id": payment.subscription_id,
            "subscription_status_after": sub_status,
            "subscription_pending_balance_after": str(sub_pending),
        },
    )
    db.commit()
    db.refresh(payment)
    db.refresh(client)

    return {
        "payment": serialize_payment(payment, db),
        "subscription_status": sub_status,
        "subscription_pending_balance": decimal_to_float(sub_pending),
        "client_credit_balance": decimal_to_float(client.credit_balance),
    }


def list_morosos(db: Session, reference_date: Optional[date] = None) -> list[dict[str, Any]]:
    """Lista de clientes morosos ordenados descendentemente por days_overdue (RF-28, RF-41)."""
    today = reference_date or today_lima()
    sync_subscription_statuses(db, today)
    biz = get_or_create_business_settings(db)

    active_clients = db.scalars(select(Client).where(Client.is_active.is_(True))).all()
    items: list[dict[str, Any]] = []
    for client in active_clients:
        info = get_client_moroso_info(db, client, today)
        if not info["is_moroso"]:
            continue
        sub: Optional[Subscription] = info["primary_subscription"]
        plan_name = sub.plan_name_snapshot if sub else ""
        end_date = sub.end_date if sub else None
        sub_status = sub.status if sub else "sin_plan"
        pending = info["total_pending_debt"]
        days_overdue = info["days_overdue"]

        wa_url = build_whatsapp_collection_url(
            phone=client.phone,
            client_name=client.full_name,
            business_name=biz.business_name,
            pending_balance=pending,
            plan_name=plan_name,
            end_date=end_date,
            days_overdue=days_overdue,
        )
        items.append(
            {
                "client_id": client.id,
                "full_name": client.full_name,
                "dni": client.dni,
                "phone": client.phone,
                "subscription_id": sub.id if sub else None,
                "plan_name": plan_name,
                "subscription_status": sub_status,
                "end_date": end_date.isoformat() if end_date else None,
                "end_date_obj": end_date,
                "end_date_formatted": format_date_pe(end_date) if end_date else "",
                "pending_balance": decimal_to_float(pending),
                "days_overdue": days_overdue,
                "whatsapp_collection_url": wa_url,
            }
        )

    items.sort(key=lambda x: (-x["days_overdue"], -x["pending_balance"], x["full_name"]))
    return items

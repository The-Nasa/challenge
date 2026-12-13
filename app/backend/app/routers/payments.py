from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import AppException, settings
from app.database import get_db
from app.models import Client, Payment, Subscription, User
from app.schemas import PaymentCreateRequest, PaymentVoidRequest
from app.security import require_admin
from app.services.audit_service import get_or_create_business_settings, record_audit
from app.services.payment_service import create_payment, list_morosos, serialize_payment, void_payment
from app.services.subscription_service import calculate_pending_balance
from app.utils.pdf_utils import generate_payment_receipt_pdf
from app.utils.uploads import media_type_for_filename, validate_and_save_image

router = APIRouter(prefix="/api/v1/payments", tags=["Pagos"])

MAX_VOUCHER_BYTES = 5 * 1024 * 1024  # 5 MB


@router.get("")
def list_payments(
    client_id: Optional[int] = Query(default=None),
    subscription_id: Optional[int] = Query(default=None),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    method: Optional[str] = Query(default=None),
    include_voided: bool = Query(default=True),
    include_internal: bool = Query(default=False),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    stmt = select(Payment)
    if client_id is not None:
        stmt = stmt.where(Payment.client_id == client_id)
    if subscription_id is not None:
        stmt = stmt.where(Payment.subscription_id == subscription_id)
    if date_from is not None:
        stmt = stmt.where(Payment.payment_date >= date_from)
    if date_to is not None:
        stmt = stmt.where(Payment.payment_date <= date_to)
    if method and method.strip() and method.strip().lower() != "todos":
        stmt = stmt.where(Payment.method == method.strip().lower())
    if not include_voided:
        stmt = stmt.where(Payment.is_voided.is_(False))
    if not include_internal:
        stmt = stmt.where(Payment.is_internal.is_(False))

    stmt = stmt.order_by(Payment.payment_date.desc(), Payment.id.desc())
    payments = db.scalars(stmt).all()
    return [serialize_payment(p, db) for p in payments]


@router.post("", status_code=status.HTTP_201_CREATED)
def api_create_payment(
    req: PaymentCreateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return create_payment(db, req, admin)


@router.get("/morosos")
def api_list_morosos(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    items = list_morosos(db)
    # Limpiar campo auxiliar end_date_obj antes de serializar JSON
    return [{k: v for k, v in item.items() if k != "end_date_obj"} for item in items]


@router.post("/{payment_id}/voucher")
async def upload_payment_voucher(
    payment_id: int,
    file: UploadFile = File(...),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    payment = db.get(Payment, payment_id)
    if payment is None:
        raise AppException(404, "Pago no encontrado", code="PAYMENT_NOT_FOUND")

    data = await file.read()
    filename = validate_and_save_image(
        data=data,
        content_type=file.content_type,
        max_bytes=MAX_VOUCHER_BYTES,
        dest_dir=settings.vouchers_dir,
    )

    # Remover voucher anterior si existía
    if payment.voucher_path:
        old_file = settings.vouchers_dir / payment.voucher_path
        if old_file.exists():
            try:
                old_file.unlink()
            except OSError:
                pass

    payment.voucher_path = filename
    record_audit(
        db=db,
        entity_type="payment",
        entity_id=payment.id,
        action="UPDATE",
        user=admin,
        details={"receipt_number": payment.receipt_number, "voucher_uploaded": filename},
    )
    db.commit()

    return {
        "payment_id": payment.id,
        "voucher_url": f"/api/v1/payments/{payment.id}/voucher",
    }


@router.get("/{payment_id}/voucher")
def get_payment_voucher(
    payment_id: int,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    payment = db.get(Payment, payment_id)
    if payment is None or not payment.voucher_path:
        raise AppException(404, "Comprobante de pago no encontrado", code="VOUCHER_NOT_FOUND")

    file_path = (settings.vouchers_dir / payment.voucher_path).resolve()
    base_dir = settings.vouchers_dir.resolve()
    if base_dir not in file_path.parents or not file_path.exists():
        raise AppException(404, "Archivo de comprobante no encontrado", code="VOUCHER_NOT_FOUND")

    return Response(content=file_path.read_bytes(), media_type=media_type_for_filename(file_path.name))


@router.post("/{payment_id}/void")
def api_void_payment(
    payment_id: int,
    req: PaymentVoidRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return void_payment(db, payment_id, req.void_reason, admin)


@router.get("/{payment_id}/receipt")
def get_payment_receipt(
    payment_id: int,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    payment = db.get(Payment, payment_id)
    if payment is None:
        raise AppException(404, "Pago no encontrado", code="PAYMENT_NOT_FOUND")

    client = db.get(Client, payment.client_id)
    sub = db.get(Subscription, payment.subscription_id) if payment.subscription_id else None
    biz = get_or_create_business_settings(db)
    pending = calculate_pending_balance(db, sub) if sub is not None else Decimal("0.00")

    logo_file = (settings.logos_dir / biz.logo_path) if biz.logo_path else None
    pdf_bytes = generate_payment_receipt_pdf(
        business={
            "business_name": biz.business_name,
            "ruc": biz.ruc,
            "phone": biz.phone,
            "address": biz.address,
        },
        payment={
            "receipt_number": payment.receipt_number,
            "payment_date": payment.payment_date,
            "method": payment.method,
            "operation_number": payment.operation_number,
            "amount": payment.amount,
            "applied_amount": payment.applied_amount,
            "credit_generated": payment.credit_generated,
            "notes": payment.notes,
            "is_voided": payment.is_voided,
            "void_reason": payment.void_reason,
            "voided_at": payment.voided_at,
        },
        client={
            "full_name": client.full_name if client else "",
            "dni": client.dni if client else "",
            "phone": client.phone if client else "",
            "address": client.address if client else "",
            "zone": client.zone if client else "",
        },
        subscription=(
            {
                "plan_name_snapshot": sub.plan_name_snapshot,
                "start_date": sub.start_date,
                "end_date": sub.end_date,
            }
            if sub
            else None
        ),
        pending_balance=pending,
        logo_file_path=logo_file,
    )

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="recibo-{payment.receipt_number}.pdf"'},
    )

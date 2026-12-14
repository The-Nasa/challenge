"""Payments, vouchers, PDF receipts, and admin refunds router (RF-23..RF-26)."""
from __future__ import annotations

from datetime import date
from typing import Literal, Optional

from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_payment_service
from app.schemas import (
    PaymentConfirmResponse,
    PaymentCreateRequest,
    PaymentOut,
    RefundExecutionResponse,
    RefundRequest,
)
from app.security import CurrentUser, require_roles
from app.services.payment_service import PaymentService

router = APIRouter(prefix="/api/payments", tags=["Pagos"])


@router.post(
    "",
    response_model=PaymentConfirmResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar y confirmar pago exacto de una orden (activa emisión QR, RF-23)",
)
def create_payment(
    payload: PaymentCreateRequest,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles("comprador", "organizador", "admin")),
    service: PaymentService = Depends(get_payment_service),
) -> PaymentConfirmResponse:
    return service.create_payment(db, payload, current_user)


@router.get(
    "",
    response_model=list[PaymentOut],
    summary="Listar pagos según rol (RF-23)",
)
def list_payments(
    event_id: Optional[int] = Query(default=None, ge=1),
    status_filter: Optional[Literal["confirmado", "reembolsado"]] = Query(default=None, alias="status"),
    payment_method: Optional[Literal["yape", "plin", "tarjeta", "transferencia"]] = Query(default=None),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles("comprador", "organizador", "admin")),
    service: PaymentService = Depends(get_payment_service),
) -> list[PaymentOut]:
    payments = service.list_payments(
        db,
        current_user,
        event_id=event_id,
        status=status_filter,
        payment_method=payment_method,
        date_from=date_from,
        date_to=date_to,
    )
    return [PaymentOut.model_validate(p) for p in payments]


@router.get(
    "/{payment_id}",
    response_model=PaymentOut,
    summary="Detalle de un pago",
)
def get_payment(
    payment_id: int,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles("comprador", "organizador", "admin")),
    service: PaymentService = Depends(get_payment_service),
) -> PaymentOut:
    payment = service.get_payment(db, payment_id, current_user)
    return PaymentOut.model_validate(payment)


@router.post(
    "/{payment_id}/voucher",
    response_model=PaymentOut,
    summary="Adjuntar imagen de comprobante PNG/JPEG/WEBP (RF-24)",
)
async def upload_voucher(
    payment_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles("comprador", "organizador", "admin")),
    service: PaymentService = Depends(get_payment_service),
) -> PaymentOut:
    content = await file.read()
    payment = service.upload_voucher(db, payment_id, content, current_user)
    return PaymentOut.model_validate(payment)


@router.get(
    "/{payment_id}/receipt/pdf",
    summary="Descargar boleta/comprobante de compra en PDF (RF-25)",
)
def download_receipt_pdf(
    payment_id: int,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles("comprador", "organizador", "admin")),
    service: PaymentService = Depends(get_payment_service),
) -> Response:
    payment, pdf_bytes = service.build_receipt_pdf(db, payment_id, current_user)
    filename = f"boleta-{payment.receipt_number}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post(
    "/{payment_id}/refund",
    response_model=RefundExecutionResponse,
    tags=["Reembolsos"],
    summary="Reembolsar pago con motivo obligatorio, invalidar QR y liberar aforo (solo admin, RF-26)",
)
def refund_payment(
    payment_id: int,
    payload: RefundRequest,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles("admin")),
    service: PaymentService = Depends(get_payment_service),
) -> RefundExecutionResponse:
    return service.refund_payment(db, payment_id, payload, current_user)

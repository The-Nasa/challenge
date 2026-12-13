from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Literal, Optional

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Client, Delivery, Payment, User
from app.security import require_admin
from app.services.audit_service import get_or_create_business_settings
from app.services.delivery_service import serialize_delivery
from app.services.payment_service import list_morosos, serialize_payment
from app.utils.excel_utils import (
    generate_debts_report_xlsx,
    generate_deliveries_report_xlsx,
    generate_payments_report_xlsx,
)
from app.utils.pdf_utils import (
    generate_debts_report_pdf,
    generate_deliveries_report_pdf,
    generate_payments_report_pdf,
)
from app.utils.time_utils import decimal_to_float, format_date_pe, to_decimal, today_lima

router = APIRouter(prefix="/api/v1/reports", tags=["Reportes"])

XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _period_label(date_from: Optional[date], date_to: Optional[date]) -> str:
    if date_from and date_to:
        return f"Periodo: {format_date_pe(date_from)} al {format_date_pe(date_to)}"
    if date_from:
        return f"Desde: {format_date_pe(date_from)}"
    if date_to:
        return f"Hasta: {format_date_pe(date_to)}"
    return f"Generado el {format_date_pe(today_lima())}"


@router.get("/payments")
def report_payments(
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    method: Optional[str] = Query(default=None),
    include_voided: bool = Query(default=False),
    export: Literal["json", "xlsx", "pdf"] = Query(default="json"),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    stmt = select(Payment).where(Payment.is_internal.is_(False))
    if date_from is not None:
        stmt = stmt.where(Payment.payment_date >= date_from)
    if date_to is not None:
        stmt = stmt.where(Payment.payment_date <= date_to)
    if method and method.strip() and method.strip().lower() != "todos":
        stmt = stmt.where(Payment.method == method.strip().lower())
    if not include_voided:
        stmt = stmt.where(Payment.is_voided.is_(False))

    stmt = stmt.order_by(Payment.payment_date.desc(), Payment.id.desc())
    payments = db.scalars(stmt).all()

    total_amount = Decimal("0.00")
    by_method: dict[str, Decimal] = {}
    items = []
    for p in payments:
        ser = serialize_payment(p, db)
        ser["payment_date_obj"] = p.payment_date
        items.append(ser)
        if not p.is_voided:
            amt = to_decimal(p.amount)
            total_amount = to_decimal(total_amount + amt)
            by_method[p.method] = to_decimal(by_method.get(p.method, Decimal("0.00")) + amt)

    report_payload = {
        "total_amount": decimal_to_float(total_amount),
        "count": len(items),
        "by_method": {k: decimal_to_float(v) for k, v in by_method.items()},
        "items": items,
    }

    biz = get_or_create_business_settings(db)
    period = _period_label(date_from, date_to)

    if export == "xlsx":
        content = generate_payments_report_xlsx(biz.business_name, report_payload, period)
        return Response(
            content=content,
            media_type=XLSX_MEDIA_TYPE,
            headers={"Content-Disposition": 'attachment; filename="reporte-pagos.xlsx"'},
        )
    if export == "pdf":
        content = generate_payments_report_pdf(biz.business_name, report_payload, period)
        return Response(
            content=content,
            media_type="application/pdf",
            headers={"Content-Disposition": 'attachment; filename="reporte-pagos.pdf"'},
        )

    report_payload["items"] = [{k: v for k, v in item.items() if k != "payment_date_obj"} for item in items]
    return report_payload


@router.get("/debts")
def report_debts(
    export: Literal["json", "xlsx", "pdf"] = Query(default="json"),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    morosos = list_morosos(db)
    total_debt = sum((to_decimal(item["pending_balance"]) for item in morosos), Decimal("0.00"))

    report_payload = {
        "total_debt": decimal_to_float(total_debt),
        "count": len(morosos),
        "items": morosos,
    }

    biz = get_or_create_business_settings(db)
    gen_label = f"Generado el {format_date_pe(today_lima())}"

    if export == "xlsx":
        content = generate_debts_report_xlsx(biz.business_name, report_payload, gen_label)
        return Response(
            content=content,
            media_type=XLSX_MEDIA_TYPE,
            headers={"Content-Disposition": 'attachment; filename="reporte-deudas.xlsx"'},
        )
    if export == "pdf":
        content = generate_debts_report_pdf(biz.business_name, report_payload, gen_label)
        return Response(
            content=content,
            media_type="application/pdf",
            headers={"Content-Disposition": 'attachment; filename="reporte-deudas.pdf"'},
        )

    report_payload["items"] = [{k: v for k, v in item.items() if k != "end_date_obj"} for item in morosos]
    return report_payload


@router.get("/deliveries")
def report_deliveries(
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    client_id: Optional[int] = Query(default=None),
    status: Optional[str] = Query(default=None),
    zone: Optional[str] = Query(default=None),
    export: Literal["json", "xlsx", "pdf"] = Query(default="json"),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    stmt = select(Delivery).join(Client, Delivery.client_id == Client.id)
    if date_from is not None:
        stmt = stmt.where(Delivery.delivery_date >= date_from)
    if date_to is not None:
        stmt = stmt.where(Delivery.delivery_date <= date_to)
    if client_id is not None:
        stmt = stmt.where(Delivery.client_id == client_id)
    if status and status.strip() and status.strip().lower() != "todos":
        stmt = stmt.where(Delivery.status == status.strip().lower())
    if zone and zone.strip():
        stmt = stmt.where(Delivery.zone_snapshot.ilike(zone.strip()))

    stmt = stmt.order_by(Delivery.delivery_date.desc(), Delivery.zone_snapshot.asc(), Delivery.route_order_snapshot.asc())
    deliveries = db.scalars(stmt).all()

    summary = {
        "total": len(deliveries),
        "pendiente": sum(1 for d in deliveries if d.status == "pendiente"),
        "entregada": sum(1 for d in deliveries if d.status == "entregada"),
        "no_entregada": sum(1 for d in deliveries if d.status == "no_entregada"),
        "reprogramada": sum(1 for d in deliveries if d.status == "reprogramada"),
    }

    items = []
    for d in deliveries:
        ser = serialize_delivery(d, db)
        ser["delivery_date_obj"] = d.delivery_date
        ser["delivered_at_obj"] = d.delivered_at
        ser["rescheduled_to_date_obj"] = d.rescheduled_to_date
        items.append(ser)

    report_payload = {"summary": summary, "items": items}
    biz = get_or_create_business_settings(db)
    period = _period_label(date_from, date_to)

    if export == "xlsx":
        content = generate_deliveries_report_xlsx(biz.business_name, report_payload, period)
        return Response(
            content=content,
            media_type=XLSX_MEDIA_TYPE,
            headers={"Content-Disposition": 'attachment; filename="reporte-entregas.xlsx"'},
        )
    if export == "pdf":
        content = generate_deliveries_report_pdf(biz.business_name, report_payload, period)
        return Response(
            content=content,
            media_type="application/pdf",
            headers={"Content-Disposition": 'attachment; filename="reporte-entregas.pdf"'},
        )

    clean_items = [
        {k: v for k, v in item.items() if k not in ("delivery_date_obj", "delivered_at_obj", "rescheduled_to_date_obj")}
        for item in items
    ]
    return {"summary": summary, "items": clean_items}

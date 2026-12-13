from __future__ import annotations

from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.config import AppException
from app.database import get_db
from app.models import Client, Delivery, Payment, Subscription, User
from app.schemas import ClientCreateRequest, ClientUpdateRequest, StatusToggleRequest
from app.security import get_current_user, require_admin
from app.services.audit_service import get_or_create_business_settings, record_audit
from app.services.delivery_service import serialize_delivery
from app.services.payment_service import serialize_payment
from app.services.subscription_service import (
    calculate_pending_balance,
    get_client_derived_status,
    get_client_moroso_info,
    get_latest_non_cancelled_subscription,
    get_live_subscription,
    serialize_subscription,
    sync_subscription_statuses,
)
from app.utils.time_utils import decimal_to_float, now_utc, today_lima
from app.utils.whatsapp import build_whatsapp_collection_url, build_whatsapp_renewal_url

router = APIRouter(prefix="/api/v1/clients", tags=["Clientes"])


def _serialize_client_list_item(db: Session, client: Client, today) -> dict:
    moroso_info = get_client_moroso_info(db, client, today)
    derived = get_client_derived_status(db, client, today)
    current_sub = get_live_subscription(db, client.id) or get_latest_non_cancelled_subscription(db, client.id)

    sub_summary = None
    if current_sub is not None:
        sub_summary = {
            "id": current_sub.id,
            "plan_id": current_sub.plan_id,
            "plan_name": current_sub.plan_name_snapshot,
            "status": current_sub.status,
            "start_date": current_sub.start_date.isoformat(),
            "end_date": current_sub.end_date.isoformat(),
            "agreed_price": decimal_to_float(current_sub.agreed_price),
            "pending_balance": decimal_to_float(calculate_pending_balance(db, current_sub)),
        }

    return {
        "id": client.id,
        "full_name": client.full_name,
        "dni": client.dni,
        "phone": client.phone,
        "address": client.address,
        "reference": client.reference,
        "zone": client.zone,
        "route_order": client.route_order,
        "email": client.email,
        "notes": client.notes,
        "credit_balance": decimal_to_float(client.credit_balance),
        "is_active": client.is_active,
        "derived_status": derived,
        "is_moroso": moroso_info["is_moroso"],
        "pending_debt": decimal_to_float(moroso_info["total_pending_debt"]),
        "current_subscription": sub_summary,
        "created_at": client.created_at.isoformat() if client.created_at else None,
        "updated_at": client.updated_at.isoformat() if client.updated_at else None,
    }


@router.get("")
def list_clients(
    search: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default="todos", alias="status"),
    zone: Optional[str] = Query(default=None),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    today = today_lima()
    sync_subscription_statuses(db, today)

    stmt = select(Client)
    if search and search.strip():
        q = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Client.full_name.ilike(q),
                Client.dni.ilike(q),
                Client.phone.ilike(q),
            )
        )
    if zone and zone.strip():
        stmt = stmt.where(Client.zone.ilike(zone.strip()))

    stmt = stmt.order_by(Client.full_name.asc())
    clients = db.scalars(stmt).all()

    results = [_serialize_client_list_item(db, c, today) for c in clients]
    if status_filter and status_filter.strip().lower() != "todos":
        target = status_filter.strip().lower()
        results = [item for item in results if item["derived_status"] == target]

    return results


@router.post("", status_code=status.HTTP_201_CREATED)
def create_client(
    req: ClientCreateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if db.scalar(select(Client).where(Client.dni == req.dni)) is not None:
        raise AppException(409, "Ya existe un cliente registrado con ese DNI", code="DUPLICATE_DNI")
    if db.scalar(select(Client).where(Client.phone == req.phone)) is not None:
        raise AppException(409, "Ya existe un cliente registrado con ese número de celular", code="DUPLICATE_PHONE")

    now = now_utc()
    client = Client(
        full_name=req.full_name,
        dni=req.dni,
        phone=req.phone,
        address=req.address,
        reference=req.reference,
        zone=req.zone or "General",
        route_order=req.route_order,
        email=str(req.email).lower() if req.email else None,
        notes=req.notes,
        credit_balance=Decimal("0.00"),
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db.add(client)
    db.flush()
    record_audit(
        db=db,
        entity_type="client",
        entity_id=client.id,
        action="CREATE",
        user=admin,
        details={"full_name": client.full_name, "dni": client.dni, "phone": client.phone},
    )
    db.commit()
    db.refresh(client)
    return _serialize_client_list_item(db, client, today_lima())


@router.get("/{client_id}")
def get_client_detail(
    client_id: int,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    today = today_lima()
    sync_subscription_statuses(db, today)

    client = db.get(Client, client_id)
    if client is None:
        raise AppException(404, "Cliente no encontrado", code="CLIENT_NOT_FOUND")

    biz = get_or_create_business_settings(db)
    moroso_info = get_client_moroso_info(db, client, today)
    derived = get_client_derived_status(db, client, today)

    all_subs = db.scalars(
        select(Subscription).where(Subscription.client_id == client.id).order_by(Subscription.id.desc())
    ).all()
    current_sub = get_live_subscription(db, client.id) or get_latest_non_cancelled_subscription(db, client.id)

    payments = db.scalars(
        select(Payment).where(Payment.client_id == client.id).order_by(Payment.id.desc())
    ).all()
    deliveries = db.scalars(
        select(Delivery).where(Delivery.client_id == client.id).order_by(Delivery.delivery_date.desc()).limit(60)
    ).all()

    whatsapp_collection_url = None
    whatsapp_renewal_url = None

    if moroso_info["is_moroso"] and moroso_info["primary_subscription"] is not None:
        psub = moroso_info["primary_subscription"]
        whatsapp_collection_url = build_whatsapp_collection_url(
            phone=client.phone,
            client_name=client.full_name,
            business_name=biz.business_name,
            pending_balance=moroso_info["total_pending_debt"],
            plan_name=psub.plan_name_snapshot,
            end_date=psub.end_date,
            days_overdue=moroso_info["days_overdue"],
        )

    if current_sub is not None and current_sub.status in ("por_vencer", "vencida"):
        whatsapp_renewal_url = build_whatsapp_renewal_url(
            phone=client.phone,
            client_name=client.full_name,
            business_name=biz.business_name,
            plan_name=current_sub.plan_name_snapshot,
            end_date=current_sub.end_date,
            is_expired=(current_sub.status == "vencida"),
        )

    return {
        "id": client.id,
        "full_name": client.full_name,
        "dni": client.dni,
        "phone": client.phone,
        "address": client.address,
        "reference": client.reference,
        "zone": client.zone,
        "route_order": client.route_order,
        "email": client.email,
        "notes": client.notes,
        "credit_balance": decimal_to_float(client.credit_balance),
        "is_active": client.is_active,
        "derived_status": derived,
        "is_moroso": moroso_info["is_moroso"],
        "total_pending_debt": decimal_to_float(moroso_info["total_pending_debt"]),
        "pending_debt": decimal_to_float(moroso_info["total_pending_debt"]),
        "days_overdue": moroso_info["days_overdue"],
        "current_subscription": serialize_subscription(db, current_sub, today) if current_sub else None,
        "subscriptions": [serialize_subscription(db, s, today) for s in all_subs],
        "payments": [serialize_payment(p, db) for p in payments],
        "deliveries": [serialize_delivery(d, db) for d in deliveries],
        "whatsapp_collection_url": whatsapp_collection_url,
        "whatsapp_renewal_url": whatsapp_renewal_url,
        "created_at": client.created_at.isoformat() if client.created_at else None,
        "updated_at": client.updated_at.isoformat() if client.updated_at else None,
    }


@router.put("/{client_id}")
def update_client(
    client_id: int,
    req: ClientUpdateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    client = db.get(Client, client_id)
    if client is None:
        raise AppException(404, "Cliente no encontrado", code="CLIENT_NOT_FOUND")

    if req.dni is not None:
        dup_dni = db.scalar(select(Client).where(Client.dni == req.dni, Client.id != client.id))
        if dup_dni is not None:
            raise AppException(409, "El DNI ya pertenece a otro cliente", code="DUPLICATE_DNI")
        client.dni = req.dni

    if req.phone is not None:
        dup_phone = db.scalar(select(Client).where(Client.phone == req.phone, Client.id != client.id))
        if dup_phone is not None:
            raise AppException(409, "El celular ya pertenece a otro cliente", code="DUPLICATE_PHONE")
        client.phone = req.phone

    if req.full_name is not None:
        client.full_name = req.full_name.strip()
    if req.address is not None:
        client.address = req.address.strip()
    if req.reference is not None:
        client.reference = req.reference.strip()
    if req.zone is not None:
        client.zone = req.zone.strip() or "General"
    if req.route_order is not None:
        client.route_order = req.route_order
    if "email" in req.model_fields_set:
        client.email = str(req.email).lower() if req.email else None
    if req.notes is not None:
        client.notes = req.notes.strip()

    client.updated_at = now_utc()
    record_audit(
        db=db,
        entity_type="client",
        entity_id=client.id,
        action="UPDATE",
        user=admin,
        details={"full_name": client.full_name, "dni": client.dni, "phone": client.phone},
    )
    db.commit()
    db.refresh(client)
    return _serialize_client_list_item(db, client, today_lima())


@router.patch("/{client_id}/status")
def toggle_client_status(
    client_id: int,
    req: StatusToggleRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    client = db.get(Client, client_id)
    if client is None:
        raise AppException(404, "Cliente no encontrado", code="CLIENT_NOT_FOUND")

    client.is_active = req.is_active
    client.updated_at = now_utc()
    record_audit(
        db=db,
        entity_type="client",
        entity_id=client.id,
        action="ACTIVATE" if req.is_active else "DEACTIVATE",
        user=admin,
        details={"full_name": client.full_name, "is_active": req.is_active},
    )
    db.commit()
    db.refresh(client)
    return _serialize_client_list_item(db, client, today_lima())

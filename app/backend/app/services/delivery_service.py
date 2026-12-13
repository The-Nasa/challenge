from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import AppException
from app.models import Client, Delivery, Subscription, User
from app.schemas import DeliveryReorderItem, DeliveryUpdateRequest
from app.services.audit_service import get_or_create_business_settings, record_audit
from app.services.subscription_service import (
    has_active_suspension_on_date,
    is_client_moroso,
    sync_single_subscription_status,
    sync_subscription_statuses,
)
from app.utils.time_utils import (
    add_service_days,
    decimal_to_float,
    format_date_pe,
    is_service_day,
    next_service_day,
    now_lima,
    now_utc,
    to_decimal,
    to_lima,
    today_lima,
)


def serialize_delivery(delivery: Delivery, db: Optional[Session] = None) -> dict[str, Any]:
    client = delivery.client or (db.get(Client, delivery.client_id) if db else None)
    sub = delivery.subscription or (db.get(Subscription, delivery.subscription_id) if db else None)
    delivered_lima = to_lima(delivery.delivered_at) if delivery.delivered_at else None

    return {
        "id": delivery.id,
        "delivery_date": delivery.delivery_date.isoformat(),
        "delivery_date_formatted": format_date_pe(delivery.delivery_date),
        "client_id": delivery.client_id,
        "client_name": client.full_name if client else "",
        "client_phone": client.phone if client else "",
        "address": client.address if client else "",
        "reference": client.reference if client else "",
        "notes": delivery.notes or (client.notes if client else ""),
        "client_notes": client.notes if client else "",
        "delivery_notes": delivery.notes,
        "included_meals": sub.included_meals_snapshot if sub else "",
        "zone": delivery.zone_snapshot,
        "route_order": delivery.route_order_snapshot,
        "subscription_id": delivery.subscription_id,
        "status": delivery.status,
        "delivered_at": delivered_lima.isoformat() if delivered_lima else None,
        "failure_reason": delivery.failure_reason,
        "non_delivery_policy": delivery.non_delivery_policy,
        "policy_applied": delivery.policy_applied,
        "rescheduled_to_date": delivery.rescheduled_to_date.isoformat() if delivery.rescheduled_to_date else None,
        "rescheduled_to_date_formatted": format_date_pe(delivery.rescheduled_to_date) if delivery.rescheduled_to_date else None,
    }


def _find_eligible_subscription_for_date(
    db: Session,
    client: Client,
    target_date: date,
    today_ref: date,
) -> Optional[Subscription]:
    """Evalúa Regla de Negocio 2 completa (5 condiciones en DATA_MODEL.md 4.7)."""
    if not client.is_active:
        return None
    if is_client_moroso(db, client, today_ref):
        return None

    subs = db.scalars(
        select(Subscription).where(
            Subscription.client_id == client.id,
            Subscription.status.in_(("activa", "por_vencer")),
            Subscription.start_date <= target_date,
            Subscription.end_date >= target_date,
        )
    ).all()

    for sub in subs:
        if not is_service_day(target_date, sub.service_days_snapshot):
            continue
        if has_active_suspension_on_date(db, sub.id, target_date):
            continue
        return sub
    return None


def get_daily_deliveries(
    db: Session,
    target_date: Optional[date] = None,
    zone: Optional[str] = None,
    status: Optional[str] = None,
    today_ref: Optional[date] = None,
) -> dict[str, Any]:
    """Genera/depura y retorna la lista diaria de entregas ordenada por zona y ruta (RF-34, RF-36, Regla 2)."""
    today = today_ref or today_lima()
    del_date = target_date or today
    sync_subscription_statuses(db, today)

    # 1. Evaluar todos los clientes activos para determinar elegibles en target_date
    all_clients = db.scalars(select(Client)).all()
    eligible_map: dict[int, tuple[Client, Subscription]] = {}
    for client in all_clients:
        sub = _find_eligible_subscription_for_date(db, client, del_date, today)
        if sub is not None:
            eligible_map[client.id] = (client, sub)

    # 2. Cargar entregas existentes para del_date
    existing_deliveries = db.scalars(
        select(Delivery).where(Delivery.delivery_date == del_date)
    ).all()
    existing_by_client: dict[int, Delivery] = {d.client_id: d for d in existing_deliveries}

    mutated = False

    # 3. Eliminar entregas en estado 'pendiente' de clientes que dejaron de ser elegibles (Regla 2)
    for client_id, delivery in list(existing_by_client.items()):
        if client_id not in eligible_map and delivery.status == "pendiente":
            db.delete(delivery)
            del existing_by_client[client_id]
            mutated = True

    # 4. Autogenerar entregas 'pendiente' para elegibles faltantes
    for client_id, (client, sub) in eligible_map.items():
        if client_id not in existing_by_client:
            new_del = Delivery(
                delivery_date=del_date,
                client_id=client.id,
                subscription_id=sub.id,
                status="pendiente",
                zone_snapshot=client.zone or "General",
                route_order_snapshot=client.route_order or 0,
                notes="",
                created_at=now_utc(),
                updated_at=now_utc(),
            )
            db.add(new_del)
            existing_by_client[client_id] = new_del
            mutated = True

    if mutated:
        db.commit()

    # 5. Reconsultar ya sincronizado
    all_for_date = db.scalars(
        select(Delivery)
        .join(Client, Delivery.client_id == Client.id)
        .where(Delivery.delivery_date == del_date)
        .order_by(
            Delivery.zone_snapshot.asc(),
            Delivery.route_order_snapshot.asc(),
            Client.full_name.asc(),
        )
    ).all()

    zones = sorted({d.zone_snapshot for d in all_for_date})
    summary = {
        "total": len(all_for_date),
        "pendiente": sum(1 for d in all_for_date if d.status == "pendiente"),
        "entregada": sum(1 for d in all_for_date if d.status == "entregada"),
        "no_entregada": sum(1 for d in all_for_date if d.status == "no_entregada"),
        "reprogramada": sum(1 for d in all_for_date if d.status == "reprogramada"),
    }

    filtered = all_for_date
    if zone and zone.strip():
        z_lower = zone.strip().lower()
        filtered = [d for d in filtered if d.zone_snapshot.lower() == z_lower]
    if status and status.strip() and status.strip().lower() != "todos":
        s_lower = status.strip().lower()
        filtered = [d for d in filtered if d.status == s_lower]

    return {
        "date": del_date.isoformat(),
        "date_formatted": format_date_pe(del_date),
        "summary": summary,
        "zones": zones,
        "items": [serialize_delivery(d, db) for d in filtered],
    }


def update_delivery(
    db: Session,
    delivery_id: int,
    req: DeliveryUpdateRequest,
    user: User,
    today_ref: Optional[date] = None,
) -> dict[str, Any]:
    """Actualiza estado de entrega con hora de entrega y política reponer/descontar (RF-35, RF-37, RF-38)."""
    today = today_ref or today_lima()
    delivery = db.get(Delivery, delivery_id)
    if delivery is None:
        raise AppException(404, "Entrega no encontrada", code="DELIVERY_NOT_FOUND")

    sub = db.get(Subscription, delivery.subscription_id)
    client = db.get(Client, delivery.client_id)
    policy_effect: dict[str, Any] = {}

    if req.notes is not None:
        delivery.notes = req.notes.strip()

    if req.status == "entregada":
        delivery.status = "entregada"
        delivery.delivered_at = req.delivered_at if req.delivered_at is not None else now_lima()
        delivery.failure_reason = None

    elif req.status == "no_entregada":
        reason = (req.failure_reason or "").strip()
        if not reason:
            raise AppException(
                400,
                "Debe ingresar un motivo cuando la entrega se marca como no entregada",
                code="FAILURE_REASON_REQUIRED",
            )
        delivery.status = "no_entregada"
        delivery.failure_reason = reason
        delivery.delivered_at = None

        if not delivery.policy_applied:
            biz = get_or_create_business_settings(db)
            policy = req.non_delivery_policy or biz.default_non_delivery_policy
            delivery.non_delivery_policy = policy
            delivery.policy_applied = True

            if policy == "reponer" and sub is not None:
                old_end = sub.end_date
                new_end = add_service_days(sub.end_date, 1, sub.service_days_snapshot)
                sub.end_date = new_end
                sub.updated_at = now_utc()
                sync_single_subscription_status(db, sub, today)
                policy_effect = {
                    "policy": "reponer",
                    "previous_end_date": old_end.isoformat(),
                    "new_end_date": new_end.isoformat(),
                    "message": f"Se repuso 1 día de servicio. Nuevo vencimiento: {format_date_pe(new_end)}",
                }
            elif policy == "descontar" and sub is not None and client is not None:
                daily_rate = (
                    to_decimal(sub.agreed_price) / Decimal(sub.total_service_days)
                ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                client.credit_balance = to_decimal(to_decimal(client.credit_balance) + daily_rate)
                client.updated_at = now_utc()
                policy_effect = {
                    "policy": "descontar",
                    "credit_added": decimal_to_float(daily_rate),
                    "new_credit_balance": decimal_to_float(client.credit_balance),
                    "message": f"Se acreditó S/ {daily_rate:.2f} al saldo a favor del cliente",
                }
        else:
            policy_effect = {
                "policy": delivery.non_delivery_policy,
                "already_applied": True,
                "message": "La política de compensación ya había sido aplicada previamente",
            }

    elif req.status == "reprogramada":
        delivery.status = "reprogramada"
        delivery.delivered_at = None
        if req.rescheduled_to_date is not None:
            delivery.rescheduled_to_date = req.rescheduled_to_date
        else:
            service_days = sub.service_days_snapshot if sub else "lunes_a_viernes"
            delivery.rescheduled_to_date = next_service_day(delivery.delivery_date, service_days)
        if req.failure_reason:
            delivery.failure_reason = req.failure_reason.strip()

    delivery.updated_by = user.id
    delivery.updated_at = now_utc()

    record_audit(
        db=db,
        entity_type="delivery",
        entity_id=delivery.id,
        action="UPDATE",
        user=user,
        details={
            "delivery_date": delivery.delivery_date.isoformat(),
            "client_id": delivery.client_id,
            "status": delivery.status,
            "failure_reason": delivery.failure_reason,
            "policy_effect": policy_effect,
        },
    )
    db.commit()
    db.refresh(delivery)

    result = serialize_delivery(delivery, db)
    result["policy_effect"] = policy_effect
    return result


def reorder_deliveries(db: Session, items: list[DeliveryReorderItem], user: User) -> dict[str, int]:
    """Reordena zona y orden de ruta para entregas (RF-36)."""
    updated = 0
    for item in items:
        delivery = db.get(Delivery, item.delivery_id)
        if delivery is None:
            continue
        delivery.zone_snapshot = item.zone.strip()
        delivery.route_order_snapshot = item.route_order
        delivery.updated_by = user.id
        delivery.updated_at = now_utc()
        updated += 1
    db.commit()
    return {"updated": updated}


def list_delivery_history(
    db: Session,
    client_id: Optional[int] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    status: Optional[str] = None,
    zone: Optional[str] = None,
) -> list[dict[str, Any]]:
    """Historial de entregas filtrable por cliente, rango de fechas, estado y zona (RF-39)."""
    stmt = select(Delivery).join(Client, Delivery.client_id == Client.id)
    if client_id is not None:
        stmt = stmt.where(Delivery.client_id == client_id)
    if date_from is not None:
        stmt = stmt.where(Delivery.delivery_date >= date_from)
    if date_to is not None:
        stmt = stmt.where(Delivery.delivery_date <= date_to)
    if status and status.strip() and status.strip().lower() != "todos":
        stmt = stmt.where(Delivery.status == status.strip().lower())
    if zone and zone.strip():
        stmt = stmt.where(Delivery.zone_snapshot.ilike(zone.strip()))

    stmt = stmt.order_by(
        Delivery.delivery_date.desc(),
        Delivery.zone_snapshot.asc(),
        Delivery.route_order_snapshot.asc(),
        Client.full_name.asc(),
    )
    rows = db.scalars(stmt).all()
    return [serialize_delivery(d, db) for d in rows]

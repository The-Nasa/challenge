"""Domain logic for zone/locality management and RF-12 safe price updates."""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.clients.auth_client import AuditLogEntry, AuthClientProtocol
from app.dependencies import AuthenticatedUser
from app.exceptions import BadRequestError, ConflictError, NotFoundError
from app.models import TERMINAL_EVENT_STATUSES, Zone
from app.schemas import ZoneCreate, ZoneUpdate
from app.services.event_service import (
    assert_can_manage_event,
    emit_availability_transition_audit,
    load_event_or_404,
    sync_event_availability_status,
)
from app.utils.time_utils import now_lima


def _load_zone_for_event_or_404(db: Session, event_id: int, zone_id: int) -> Zone:
    stmt = select(Zone).where(Zone.id == zone_id, Zone.event_id == event_id)
    zone = db.execute(stmt).scalar_one_or_none()
    if zone is None:
        raise NotFoundError("Zona no encontrada para el evento indicado")
    return zone


def _zone_name_exists(db: Session, event_id: int, name: str, exclude_zone_id: int | None = None) -> bool:
    stmt = select(Zone.id).where(
        Zone.event_id == event_id,
        func.lower(Zone.name) == name.lower(),
    )
    if exclude_zone_id is not None:
        stmt = stmt.where(Zone.id != exclude_zone_id)
    return db.execute(stmt).scalar_one_or_none() is not None


def create_zone(
    db: Session,
    event_id: int,
    payload: ZoneCreate,
    current_user: AuthenticatedUser,
    auth_client: AuthClientProtocol,
) -> Zone:
    """Add a new ticket zone to an event (RF-10)."""
    event = load_event_or_404(db, event_id)
    assert_can_manage_event(event, current_user)

    if event.status in TERMINAL_EVENT_STATUSES:
        raise ConflictError("No se pueden agregar zonas a un evento finalizado o cancelado")

    if _zone_name_exists(db, event_id, payload.name):
        raise ConflictError(f"Ya existe una zona con el nombre '{payload.name}' en este evento")

    now = now_lima()
    zone = Zone(
        event_id=event.id,
        name=payload.name,
        price=payload.price,
        total_capacity=payload.total_capacity,
        sold_capacity=0,
        reserved_capacity=0,
        max_per_order=payload.max_per_order,
        created_at=now,
        updated_at=now,
    )
    db.add(zone)
    db.flush()

    transition = sync_event_availability_status(db, event)
    db.commit()
    db.refresh(zone)
    emit_availability_transition_audit(auth_client, event.id, transition, actor=current_user)

    auth_client.emit_audit_log(
        AuditLogEntry(
            action="ZONE_CREATED",
            entity_type="zone",
            entity_id=str(zone.id),
            actor_user_id=current_user.id,
            actor_email=current_user.email,
            actor_role=current_user.role,
            details=(
                f"Zona '{zone.name}' creada en evento #{event.id} "
                f"(precio S/ {zone.price:.2f}, aforo {zone.total_capacity})"
            ),
            ip_address=current_user.ip_address,
        )
    )
    return zone


def update_zone(
    db: Session,
    event_id: int,
    zone_id: int,
    payload: ZoneUpdate,
    current_user: AuthenticatedUser,
    auth_client: AuthClientProtocol,
) -> Zone:
    """Update zone details and price without altering past orders (RF-10, RF-12)."""
    event = load_event_or_404(db, event_id)
    assert_can_manage_event(event, current_user)

    if event.status in TERMINAL_EVENT_STATUSES:
        raise ConflictError("No se pueden editar zonas de un evento finalizado o cancelado")

    zone = _load_zone_for_event_or_404(db, event_id, zone_id)
    updates = payload.model_dump(exclude_unset=True)

    if "name" in updates and updates["name"] is not None:
        if _zone_name_exists(db, event_id, updates["name"], exclude_zone_id=zone.id):
            raise ConflictError(f"Ya existe una zona con el nombre '{updates['name']}' en este evento")

    new_total_capacity = updates.get("total_capacity", zone.total_capacity)
    new_max_per_order = updates.get("max_per_order", zone.max_per_order)
    committed = zone.sold_capacity + zone.reserved_capacity

    if new_total_capacity < committed:
        raise ConflictError(
            f"El aforo total ({new_total_capacity}) no puede ser menor que las entradas ya "
            f"vendidas y reservadas ({committed})"
        )

    if new_max_per_order > new_total_capacity:
        raise BadRequestError("max_per_order no puede ser mayor que total_capacity")

    old_price = zone.price
    for field, value in updates.items():
        if value is not None:
            setattr(zone, field, value)
    zone.updated_at = now_lima()
    db.flush()

    transition = sync_event_availability_status(db, event)
    db.commit()
    db.refresh(zone)
    emit_availability_transition_audit(auth_client, event.id, transition, actor=current_user)

    auth_client.emit_audit_log(
        AuditLogEntry(
            action="ZONE_UPDATED",
            entity_type="zone",
            entity_id=str(zone.id),
            actor_user_id=current_user.id,
            actor_email=current_user.email,
            actor_role=current_user.role,
            details=(
                f"Zona '{zone.name}' (evento #{event.id}) actualizada: "
                f"precio S/ {old_price:.2f} -> S/ {zone.price:.2f}, aforo {zone.total_capacity}"
            ),
            ip_address=current_user.ip_address,
        )
    )
    return zone


def delete_zone(
    db: Session,
    event_id: int,
    zone_id: int,
    current_user: AuthenticatedUser,
    auth_client: AuthClientProtocol,
) -> dict[str, str]:
    """Delete a zone ONLY if sold_capacity == 0 and reserved_capacity == 0 (RF-10)."""
    event = load_event_or_404(db, event_id)
    assert_can_manage_event(event, current_user)

    zone = _load_zone_for_event_or_404(db, event_id, zone_id)
    if (zone.sold_capacity + zone.reserved_capacity) > 0:
        raise ConflictError("No se puede eliminar una zona que tiene entradas vendidas o reservadas")

    zone_name = zone.name
    db.delete(zone)
    db.flush()

    transition = sync_event_availability_status(db, event)
    db.commit()
    emit_availability_transition_audit(auth_client, event.id, transition, actor=current_user)

    auth_client.emit_audit_log(
        AuditLogEntry(
            action="ZONE_DELETED",
            entity_type="zone",
            entity_id=str(zone_id),
            actor_user_id=current_user.id,
            actor_email=current_user.email,
            actor_role=current_user.role,
            details=f"Zona '{zone_name}' eliminada del evento #{event.id}",
            ip_address=current_user.ip_address,
        )
    )
    return {"message": "Zona eliminada correctamente"}

"""Domain logic for event lifecycle, RBAC ownership, status transitions, and public catalog."""
from __future__ import annotations

from datetime import date
from pathlib import Path

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.clients.auth_client import AuditLogEntry, AuthClientProtocol
from app.config import Settings
from app.dependencies import AuthenticatedUser
from app.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.models import (
    PUBLIC_CATALOG_STATUSES,
    TERMINAL_EVENT_STATUSES,
    Event,
    Zone,
)
from app.schemas import EventCreate, EventStatusUpdate, EventUpdate
from app.utils.time_utils import day_end_lima, day_start_lima, now_lima, to_lima_tz
from app.utils.uploads import resolve_media_file, save_cover_image

ALLOWED_MANUAL_TRANSITIONS: dict[str, frozenset[str]] = {
    "borrador": frozenset({"publicado", "cancelado"}),
    "publicado": frozenset({"borrador", "finalizado", "cancelado"}),
    "agotado": frozenset({"finalizado", "cancelado"}),
    "finalizado": frozenset(),
    "cancelado": frozenset(),
}


def load_event_or_404(db: Session, event_id: int) -> Event:
    """Fetch an Event with its zones eagerly loaded or raise NotFoundError."""
    stmt = select(Event).options(selectinload(Event.zones)).where(Event.id == event_id)
    event = db.execute(stmt).scalar_one_or_none()
    if event is None:
        raise NotFoundError("Evento no encontrado")
    return event


def assert_can_manage_event(event: Event, user: AuthenticatedUser) -> None:
    """Enforce admin-all / organizer-own ownership policy."""
    if user.role == "admin":
        return
    if user.role == "organizador" and event.organizer_id == user.id:
        return
    raise ForbiddenError("No tiene permisos para modificar este evento")


def sync_event_availability_status(
    db: Session,
    event: Event,
) -> tuple[str, str, str] | None:
    """Synchronize publicado <-> agotado automatically based on aggregate zone capacity.

    Returns (audit_action, previous_status, new_status) when a transition occurs, else None.
    Callers should emit the audit event after committing the DB transaction.
    """
    zones = list(db.execute(select(Zone).where(Zone.event_id == event.id)).scalars().all())
    total_cap = sum(z.total_capacity for z in zones)
    total_avail = sum(z.available_capacity for z in zones)

    previous_status = event.status
    if event.status == "publicado" and total_cap > 0 and total_avail == 0:
        event.status = "agotado"
        event.updated_at = now_lima()
        return ("EVENT_SOLD_OUT", previous_status, event.status)

    if event.status == "agotado" and total_avail > 0:
        event.status = "publicado"
        event.updated_at = now_lima()
        return ("EVENT_STATUS_CHANGED", previous_status, event.status)

    return None


def emit_availability_transition_audit(
    auth_client: AuthClientProtocol | None,
    event_id: int,
    transition: tuple[str, str, str] | None,
    actor: AuthenticatedUser | None = None,
) -> None:
    """Emit audit log for an automatic status transition after transaction commit."""
    if transition is None or auth_client is None:
        return
    audit_action, previous_status, new_status = transition
    auth_client.emit_audit_log(
        AuditLogEntry(
            action=audit_action,
            entity_type="event",
            entity_id=str(event_id),
            actor_user_id=actor.id if actor else None,
            actor_email=actor.email if actor else None,
            actor_role=actor.role if actor else "system",
            details=f"Transición automática de estado: {previous_status} -> {new_status}",
            ip_address=actor.ip_address if actor else None,
        )
    )


def list_public_events(
    db: Session,
    *,
    search: str | None = None,
    city: str | None = None,
    category: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> list[Event]:
    """List public catalog events (publicado and agotado) without authentication (RF-14)."""
    stmt = (
        select(Event)
        .options(selectinload(Event.zones))
        .where(Event.status.in_(PUBLIC_CATALOG_STATUSES))
    )

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Event.title.ilike(pattern),
                Event.city.ilike(pattern),
                Event.venue.ilike(pattern),
            )
        )
    if city and city.strip():
        stmt = stmt.where(Event.city.ilike(f"%{city.strip()}%"))
    if category and category.strip():
        stmt = stmt.where(Event.category == category.strip())
    if date_from is not None:
        stmt = stmt.where(Event.start_at >= day_start_lima(date_from))
    if date_to is not None:
        stmt = stmt.where(Event.start_at <= day_end_lima(date_to))

    stmt = stmt.order_by(Event.start_at.asc(), Event.id.asc())
    return list(db.execute(stmt).scalars().all())


def get_public_event(db: Session, event_id: int) -> Event:
    """Return a public event detail; draft events are hidden with 404 (RF-14)."""
    event = load_event_or_404(db, event_id)
    if event.status == "borrador":
        raise NotFoundError("Evento no encontrado o no disponible públicamente")
    return event


def get_media_path(filename: str, settings: Settings) -> tuple[Path, str]:
    """Resolve a sanitized uploaded cover image path safely."""
    return resolve_media_file(filename, settings.upload_dir)


def list_managed_events(
    db: Session,
    current_user: AuthenticatedUser,
    *,
    status: str | None = None,
    category: str | None = None,
    search: str | None = None,
) -> list[Event]:
    """List events scoped to the authenticated user's role."""
    stmt = select(Event).options(selectinload(Event.zones))

    if current_user.role == "organizador":
        stmt = stmt.where(Event.organizer_id == current_user.id)
    elif current_user.role == "validador":
        stmt = stmt.where(Event.status.in_(PUBLIC_CATALOG_STATUSES))

    if status and status.strip():
        stmt = stmt.where(Event.status == status.strip())
    if category and category.strip():
        stmt = stmt.where(Event.category == category.strip())
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Event.title.ilike(pattern),
                Event.city.ilike(pattern),
                Event.venue.ilike(pattern),
            )
        )

    stmt = stmt.order_by(Event.start_at.asc(), Event.id.asc())
    return list(db.execute(stmt).scalars().all())


def get_managed_event(db: Session, event_id: int, current_user: AuthenticatedUser) -> Event:
    """Return authenticated event detail respecting role visibility."""
    event = load_event_or_404(db, event_id)
    if current_user.role == "admin":
        return event
    if current_user.role == "organizador":
        if event.organizer_id != current_user.id:
            raise ForbiddenError("No tiene permisos para ver este evento")
        return event
    if current_user.role == "validador":
        if event.status == "borrador":
            raise ForbiddenError("No tiene permisos para acceder a eventos en borrador")
        return event
    raise ForbiddenError("No tiene permisos para ver este evento")


def _resolve_organizer(
    payload: EventCreate,
    current_user: AuthenticatedUser,
    auth_client: AuthClientProtocol,
) -> tuple[int, str]:
    if current_user.role == "organizador" or payload.organizer_id is None or payload.organizer_id == current_user.id:
        return current_user.id, current_user.full_name or current_user.email or f"Usuario #{current_user.id}"

    user_info = auth_client.get_user_basic(payload.organizer_id)
    if user_info is not None:
        return user_info.id, user_info.full_name
    return payload.organizer_id, f"Organizador #{payload.organizer_id}"


def create_event(
    db: Session,
    payload: EventCreate,
    current_user: AuthenticatedUser,
    auth_client: AuthClientProtocol,
) -> Event:
    """Create a new event with optional initial zones (RF-09, RF-10)."""
    if payload.status == "publicado" and not any(z.total_capacity > 0 for z in payload.zones):
        raise BadRequestError(
            "Para crear un evento en estado publicado debe configurar al menos una zona con aforo mayor a 0"
        )

    seen_names: set[str] = set()
    for zone_in in payload.zones:
        key = zone_in.name.lower()
        if key in seen_names:
            raise ConflictError(f"Nombre de zona duplicado en el evento: '{zone_in.name}'")
        seen_names.add(key)

    organizer_id, organizer_name = _resolve_organizer(payload, current_user, auth_client)
    now = now_lima()

    event = Event(
        title=payload.title,
        description=payload.description,
        category=payload.category,
        start_at=payload.start_at,
        end_at=payload.end_at,
        venue=payload.venue,
        address=payload.address,
        city=payload.city,
        cover_image_url=payload.cover_image_url,
        organizer_id=organizer_id,
        organizer_name=organizer_name,
        status=payload.status,
        created_at=now,
        updated_at=now,
    )
    for zone_in in payload.zones:
        event.zones.append(
            Zone(
                name=zone_in.name,
                price=zone_in.price,
                total_capacity=zone_in.total_capacity,
                sold_capacity=0,
                reserved_capacity=0,
                max_per_order=zone_in.max_per_order,
                created_at=now,
                updated_at=now,
            )
        )

    db.add(event)
    db.commit()
    created = load_event_or_404(db, event.id)

    auth_client.emit_audit_log(
        AuditLogEntry(
            action="EVENT_CREATED",
            entity_type="event",
            entity_id=str(created.id),
            actor_user_id=current_user.id,
            actor_email=current_user.email,
            actor_role=current_user.role,
            details=f"Evento '{created.title}' creado en estado '{created.status}' con {len(created.zones)} zona(s)",
            ip_address=current_user.ip_address,
        )
    )
    return created


def update_event(
    db: Session,
    event_id: int,
    payload: EventUpdate,
    current_user: AuthenticatedUser,
    auth_client: AuthClientProtocol,
) -> Event:
    """Update mutable metadata of an event respecting ownership (RF-09)."""
    event = load_event_or_404(db, event_id)
    assert_can_manage_event(event, current_user)

    if event.status in TERMINAL_EVENT_STATUSES:
        raise ConflictError("No se puede editar un evento finalizado o cancelado")

    updates = payload.model_dump(exclude_unset=True)
    new_start = to_lima_tz(updates["start_at"]) if "start_at" in updates and updates["start_at"] else to_lima_tz(event.start_at)
    new_end = to_lima_tz(updates["end_at"]) if "end_at" in updates and updates["end_at"] else to_lima_tz(event.end_at)
    if new_end <= new_start:
        raise BadRequestError("La fecha de fin (end_at) debe ser posterior a la fecha de inicio (start_at)")

    if "start_at" in updates and updates["start_at"] is not None:
        updates["start_at"] = new_start
    if "end_at" in updates and updates["end_at"] is not None:
        updates["end_at"] = new_end

    for field, value in updates.items():
        setattr(event, field, value)
    event.updated_at = now_lima()

    db.commit()
    updated = load_event_or_404(db, event.id)

    auth_client.emit_audit_log(
        AuditLogEntry(
            action="EVENT_UPDATED",
            entity_type="event",
            entity_id=str(updated.id),
            actor_user_id=current_user.id,
            actor_email=current_user.email,
            actor_role=current_user.role,
            details=f"Evento '{updated.title}' actualizado ({', '.join(sorted(updates.keys()))})",
            ip_address=current_user.ip_address,
        )
    )
    return updated


def update_event_status(
    db: Session,
    event_id: int,
    payload: EventStatusUpdate,
    current_user: AuthenticatedUser,
    auth_client: AuthClientProtocol,
) -> Event:
    """Execute validated event status transition according to RF-11 state machine."""
    event = load_event_or_404(db, event_id)
    assert_can_manage_event(event, current_user)

    current_status = event.status
    target_status = payload.status

    if current_status in TERMINAL_EVENT_STATUSES:
        raise ConflictError(f"Un evento en estado '{current_status}' no puede cambiar de estado")

    if target_status == current_status:
        return event

    allowed = ALLOWED_MANUAL_TRANSITIONS.get(current_status, frozenset())
    if target_status not in allowed:
        raise ConflictError(f"Transición de estado inválida: '{current_status}' -> '{target_status}'")

    if current_status == "borrador" and target_status == "publicado":
        if not any(z.total_capacity > 0 for z in event.zones):
            raise BadRequestError(
                "No se puede publicar un evento sin al menos una zona configurada con aforo mayor a 0"
            )

    if current_status == "publicado" and target_status == "borrador":
        if (event.sold_capacity + event.reserved_capacity) > 0:
            raise ConflictError(
                "No se puede volver a borrador un evento que ya tiene entradas vendidas o reservadas"
            )

    event.status = target_status
    event.updated_at = now_lima()
    db.commit()
    updated = load_event_or_404(db, event.id)

    auth_client.emit_audit_log(
        AuditLogEntry(
            action="EVENT_STATUS_CHANGED",
            entity_type="event",
            entity_id=str(updated.id),
            actor_user_id=current_user.id,
            actor_email=current_user.email,
            actor_role=current_user.role,
            details=f"Estado de evento '{updated.title}': {current_status} -> {target_status}",
            ip_address=current_user.ip_address,
        )
    )
    return updated


def delete_event(
    db: Session,
    event_id: int,
    current_user: AuthenticatedUser,
    auth_client: AuthClientProtocol,
) -> dict[str, str]:
    """Delete an event ONLY if total sold + reserved capacity is 0 (RF-13)."""
    event = load_event_or_404(db, event_id)
    assert_can_manage_event(event, current_user)

    committed_tickets = event.sold_capacity + event.reserved_capacity
    if committed_tickets > 0:
        raise ConflictError(
            "No se puede eliminar un evento que ya tiene entradas vendidas o reservadas; "
            "cancele o cierre las ventas en su lugar"
        )

    title = event.title
    db.delete(event)
    db.commit()

    auth_client.emit_audit_log(
        AuditLogEntry(
            action="EVENT_DELETED",
            entity_type="event",
            entity_id=str(event_id),
            actor_user_id=current_user.id,
            actor_email=current_user.email,
            actor_role=current_user.role,
            details=f"Evento '{title}' eliminado",
            ip_address=current_user.ip_address,
        )
    )
    return {"message": "Evento eliminado correctamente"}


def upload_event_cover(
    db: Session,
    event_id: int,
    file_bytes: bytes,
    current_user: AuthenticatedUser,
    settings: Settings,
    auth_client: AuthClientProtocol,
) -> Event:
    """Validate cover image magic bytes & size, store safely, and attach URL to event."""
    event = load_event_or_404(db, event_id)
    assert_can_manage_event(event, current_user)

    filename = save_cover_image(
        file_bytes,
        upload_dir=settings.upload_dir,
        max_size_bytes=settings.max_upload_size_bytes,
    )
    event.cover_image_url = f"/api/events/media/{filename}"
    event.updated_at = now_lima()
    db.commit()
    updated = load_event_or_404(db, event.id)

    auth_client.emit_audit_log(
        AuditLogEntry(
            action="EVENT_UPDATED",
            entity_type="event",
            entity_id=str(updated.id),
            actor_user_id=current_user.id,
            actor_email=current_user.email,
            actor_role=current_user.role,
            details=f"Portada actualizada para evento '{updated.title}': {filename}",
            ip_address=current_user.ip_address,
        )
    )
    return updated

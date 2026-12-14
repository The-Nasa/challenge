"""Atomic capacity reservation, sale confirmation, release, and internal summary KPIs."""
from __future__ import annotations

from sqlalchemy import case, select, update
from sqlalchemy.orm import Session, selectinload

from app.clients.auth_client import AuthClientProtocol
from app.exceptions import BadRequestError, ConflictError, NotFoundError
from app.models import PUBLIC_CATALOG_STATUSES, Event, Zone
from app.schemas import (
    CapacityActionRequest,
    CapacityActionResponse,
    InternalEventsSummaryOut,
    InternalZoneSnapshotOut,
)
from app.services.event_service import (
    emit_availability_transition_audit,
    load_event_or_404,
    sync_event_availability_status,
)
from app.utils.time_utils import now_lima


def _load_zone_with_event_or_404(db: Session, zone_id: int) -> Zone:
    stmt = select(Zone).options(selectinload(Zone.event)).where(Zone.id == zone_id)
    zone = db.execute(stmt).scalar_one_or_none()
    if zone is None:
        raise NotFoundError("Zona no encontrada")
    return zone


def get_internal_event(db: Session, event_id: int) -> Event:
    """Return full internal event snapshot including all zones."""
    return load_event_or_404(db, event_id)


def get_internal_zone_snapshot(db: Session, zone_id: int) -> InternalZoneSnapshotOut:
    """Return combined zone + parent event snapshot for tickets-service checkout."""
    zone = _load_zone_with_event_or_404(db, zone_id)
    event = zone.event
    return InternalZoneSnapshotOut(
        id=zone.id,
        zone_id=zone.id,
        event_id=event.id,
        name=zone.name,
        zone_name=zone.name,
        price=zone.price,
        unit_price=zone.price,
        total_capacity=zone.total_capacity,
        sold_capacity=zone.sold_capacity,
        reserved_capacity=zone.reserved_capacity,
        available_capacity=zone.available_capacity,
        max_per_order=zone.max_per_order,
        event_title=event.title,
        event_start_at=event.start_at,
        event_end_at=event.end_at,
        venue=event.venue,
        address=event.address,
        city=event.city,
        category=event.category,
        organizer_id=event.organizer_id,
        organizer_name=event.organizer_name,
        event_status=event.status,
    )


def reserve_zone_capacity(
    db: Session,
    zone_id: int,
    payload: CapacityActionRequest,
    auth_client: AuthClientProtocol,
) -> CapacityActionResponse:
    """Atomically reserve tickets (BR-01 zero overselling) and auto-sync agotado status."""
    zone = _load_zone_with_event_or_404(db, zone_id)
    event = zone.event

    if event.status != "publicado":
        raise ConflictError(
            f"El evento no está disponible para reservas (estado actual: '{event.status}')"
        )

    if payload.quantity > zone.max_per_order:
        raise BadRequestError(
            f"La cantidad solicitada ({payload.quantity}) excede el límite máximo por compra ({zone.max_per_order})"
        )

    now = now_lima()
    stmt = (
        update(Zone)
        .where(
            Zone.id == zone_id,
            (Zone.total_capacity - Zone.sold_capacity - Zone.reserved_capacity) >= payload.quantity,
        )
        .values(
            reserved_capacity=Zone.reserved_capacity + payload.quantity,
            updated_at=now,
        )
    )
    result = db.execute(stmt)
    if result.rowcount == 0:
        db.rollback()
        raise ConflictError("Aforo insuficiente en la zona seleccionada")

    db.expire_all()
    zone = _load_zone_with_event_or_404(db, zone_id)
    event = zone.event
    transition = sync_event_availability_status(db, event)
    db.commit()
    emit_availability_transition_audit(auth_client, event.id, transition)

    db.refresh(zone)
    db.refresh(event)

    return CapacityActionResponse(
        zone_id=zone.id,
        event_id=event.id,
        zone_name=zone.name,
        unit_price=zone.price,
        released=False,
        available_capacity=zone.available_capacity,
        event_status=event.status,
        reason=None,
    )


def confirm_zone_sale(
    db: Session,
    zone_id: int,
    payload: CapacityActionRequest,
) -> CapacityActionResponse:
    """Atomically transition reserved seats into sold seats upon payment confirmation."""
    _load_zone_with_event_or_404(db, zone_id)
    now = now_lima()

    stmt = (
        update(Zone)
        .where(
            Zone.id == zone_id,
            Zone.reserved_capacity >= payload.quantity,
        )
        .values(
            reserved_capacity=Zone.reserved_capacity - payload.quantity,
            sold_capacity=Zone.sold_capacity + payload.quantity,
            updated_at=now,
        )
    )
    result = db.execute(stmt)
    if result.rowcount == 0:
        db.rollback()
        raise ConflictError("No existen suficientes cupos reservados para confirmar la venta")

    db.commit()
    db.expire_all()
    zone = _load_zone_with_event_or_404(db, zone_id)
    event = zone.event

    return CapacityActionResponse(
        zone_id=zone.id,
        event_id=event.id,
        zone_name=zone.name,
        unit_price=zone.price,
        released=False,
        available_capacity=zone.available_capacity,
        event_status=event.status,
        reason=None,
    )


def release_zone_capacity(
    db: Session,
    zone_id: int,
    payload: CapacityActionRequest,
    auth_client: AuthClientProtocol,
) -> CapacityActionResponse:
    """Release reserved or sold capacity on expiration, cancellation, or non-finished refund."""
    zone = _load_zone_with_event_or_404(db, zone_id)
    event = zone.event
    source = payload.source or "reservation_cancelled"

    if source == "refund" and event.status == "finalizado":
        return CapacityActionResponse(
            zone_id=zone.id,
            event_id=event.id,
            zone_name=zone.name,
            unit_price=zone.price,
            released=False,
            available_capacity=zone.available_capacity,
            event_status=event.status,
            reason="event_finished",
        )

    now = now_lima()
    if source == "refund":
        stmt = (
            update(Zone)
            .where(Zone.id == zone_id)
            .values(
                sold_capacity=case(
                    (Zone.sold_capacity >= payload.quantity, Zone.sold_capacity - payload.quantity),
                    else_=0,
                ),
                updated_at=now,
            )
        )
    else:
        stmt = (
            update(Zone)
            .where(Zone.id == zone_id)
            .values(
                reserved_capacity=case(
                    (
                        Zone.reserved_capacity >= payload.quantity,
                        Zone.reserved_capacity - payload.quantity,
                    ),
                    else_=0,
                ),
                updated_at=now,
            )
        )

    db.execute(stmt)
    db.expire_all()
    zone = _load_zone_with_event_or_404(db, zone_id)
    event = zone.event
    transition = sync_event_availability_status(db, event)
    db.commit()
    emit_availability_transition_audit(auth_client, event.id, transition)

    db.refresh(zone)
    db.refresh(event)

    return CapacityActionResponse(
        zone_id=zone.id,
        event_id=event.id,
        zone_name=zone.name,
        unit_price=zone.price,
        released=True,
        available_capacity=zone.available_capacity,
        event_status=event.status,
        reason=source,
    )


def get_internal_summary(
    db: Session,
    organizer_id: int | None = None,
) -> InternalEventsSummaryOut:
    """Return aggregate event & capacity KPIs for payments-analytics-service dashboard (RF-28)."""
    stmt = select(Event).options(selectinload(Event.zones))
    if organizer_id is not None:
        stmt = stmt.where(Event.organizer_id == organizer_id)
    events = list(db.execute(stmt).scalars().all())

    counts = {
        "borrador": 0,
        "publicado": 0,
        "agotado": 0,
        "finalizado": 0,
        "cancelado": 0,
    }
    total_cap = 0
    sold_cap = 0
    reserved_cap = 0
    available_cap = 0

    for ev in events:
        if ev.status in counts:
            counts[ev.status] += 1
        if ev.status not in ("borrador", "cancelado"):
            total_cap += ev.total_capacity
            sold_cap += ev.sold_capacity
            reserved_cap += ev.reserved_capacity
            available_cap += ev.available_capacity

    active_events = sum(1 for ev in events if ev.status in PUBLIC_CATALOG_STATUSES)
    occupancy_pct = round((sold_cap / total_cap) * 100.0, 2) if total_cap > 0 else 0.0

    return InternalEventsSummaryOut(
        total_events=len(events),
        active_events_count=active_events,
        published_events_count=counts["publicado"],
        sold_out_events_count=counts["agotado"],
        finished_events_count=counts["finalizado"],
        cancelled_events_count=counts["cancelado"],
        draft_events_count=counts["borrador"],
        total_capacity=total_cap,
        sold_capacity=sold_cap,
        reserved_capacity=reserved_cap,
        available_capacity=available_cap,
        average_occupancy_pct=occupancy_pct,
    )

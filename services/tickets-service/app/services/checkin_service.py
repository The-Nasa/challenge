"""Door check-in validation, live attendance panel, and attendance report service (RF-21, RF-22, RF-30)."""
from __future__ import annotations

from collections import defaultdict
from datetime import date

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.clients.protocols import AuthClientProtocol
from app.config import (
    CHECKIN_DECISION_REJECTED,
    CHECKIN_DECISION_VALID,
    CHECKIN_REASON_ALREADY_USED,
    CHECKIN_REASON_CANCELLED,
    CHECKIN_REASON_INVALID,
    CHECKIN_REASON_OTHER_EVENT,
    CHECKIN_REASON_REFUNDED,
    CHECKIN_REASON_REGISTERED,
    ROLE_ORGANIZER,
    TICKET_STATUS_CANCELLED,
    TICKET_STATUS_ISSUED,
    TICKET_STATUS_REFUNDED,
    TICKET_STATUS_USED,
)
from app.exceptions import ForbiddenError
from app.models import CheckInLog, Order, Ticket
from app.schemas import (
    AttendanceReportRow,
    CheckInRequest,
    CheckInResponse,
    EventAttendanceResponse,
    RecentCheckInOut,
    TicketOut,
    ZoneAttendanceOut,
)
from app.security import CurrentUser
from app.utils.time_utils import (
    date_end_lima,
    date_start_lima,
    format_ddmmyyyy_hms,
    now_lima,
    quantize_money,
    to_lima,
)


def _record_checkin_log(
    db: Session,
    *,
    ticket: Ticket | None,
    event_id: int | None,
    qr_code: str,
    validator: CurrentUser,
    decision: str,
    reason_code: str,
) -> None:
    log_entry = CheckInLog(
        ticket_id=ticket.id if ticket is not None else None,
        event_id=ticket.event_id if ticket is not None else event_id,
        qr_code=qr_code,
        validator_user_id=validator.id,
        validator_name=validator.full_name or validator.email,
        decision=decision,
        reason_code=reason_code,
        scanned_at=now_lima(),
    )
    db.add(log_entry)
    db.commit()


def perform_checkin(
    db: Session,
    payload: CheckInRequest,
    validator: CurrentUser,
    auth_client: AuthClientProtocol,
    ip_address: str | None = None,
) -> tuple[int, CheckInResponse]:
    """Execute atomic door validation (emitido -> usado) returning (http_status, CheckInResponse)."""
    qr_code = payload.qr_code.strip().upper()
    validator_name = validator.full_name or validator.email

    ticket = db.scalars(
        select(Ticket)
        .where(Ticket.qr_payload == qr_code)
        .execution_options(populate_existing=True)
    ).first()
    if ticket is None:
        _record_checkin_log(
            db,
            ticket=None,
            event_id=payload.event_id,
            qr_code=qr_code,
            validator=validator,
            decision=CHECKIN_DECISION_REJECTED,
            reason_code=CHECKIN_REASON_INVALID,
        )
        return (
            404,
            CheckInResponse(
                valid=False,
                decision=CHECKIN_DECISION_REJECTED,
                reason_code=CHECKIN_REASON_INVALID,
                message="RECHAZADO — Código QR inválido o inexistente",
                ticket=None,
            ),
        )

    if payload.event_id is not None and ticket.event_id != payload.event_id:
        _record_checkin_log(
            db,
            ticket=ticket,
            event_id=payload.event_id,
            qr_code=qr_code,
            validator=validator,
            decision=CHECKIN_DECISION_REJECTED,
            reason_code=CHECKIN_REASON_OTHER_EVENT,
        )
        return (
            409,
            CheckInResponse(
                valid=False,
                decision=CHECKIN_DECISION_REJECTED,
                reason_code=CHECKIN_REASON_OTHER_EVENT,
                message="RECHAZADO — Este ticket pertenece a otro evento",
                ticket=TicketOut.model_validate(ticket),
            ),
        )

    if ticket.status == TICKET_STATUS_REFUNDED:
        _record_checkin_log(
            db,
            ticket=ticket,
            event_id=ticket.event_id,
            qr_code=qr_code,
            validator=validator,
            decision=CHECKIN_DECISION_REJECTED,
            reason_code=CHECKIN_REASON_REFUNDED,
        )
        return (
            409,
            CheckInResponse(
                valid=False,
                decision=CHECKIN_DECISION_REJECTED,
                reason_code=CHECKIN_REASON_REFUNDED,
                message="RECHAZADO — Ticket reembolsado",
                ticket=TicketOut.model_validate(ticket),
            ),
        )

    if ticket.status == TICKET_STATUS_CANCELLED:
        _record_checkin_log(
            db,
            ticket=ticket,
            event_id=ticket.event_id,
            qr_code=qr_code,
            validator=validator,
            decision=CHECKIN_DECISION_REJECTED,
            reason_code=CHECKIN_REASON_CANCELLED,
        )
        return (
            409,
            CheckInResponse(
                valid=False,
                decision=CHECKIN_DECISION_REJECTED,
                reason_code=CHECKIN_REASON_CANCELLED,
                message="RECHAZADO — Ticket cancelado",
                ticket=TicketOut.model_validate(ticket),
            ),
        )

    if ticket.status == TICKET_STATUS_USED:
        first_ts = format_ddmmyyyy_hms(ticket.checked_in_at) if ticket.checked_in_at else None
        _record_checkin_log(
            db,
            ticket=ticket,
            event_id=ticket.event_id,
            qr_code=qr_code,
            validator=validator,
            decision=CHECKIN_DECISION_REJECTED,
            reason_code=CHECKIN_REASON_ALREADY_USED,
        )
        return (
            409,
            CheckInResponse(
                valid=False,
                decision=CHECKIN_DECISION_REJECTED,
                reason_code=CHECKIN_REASON_ALREADY_USED,
                message=(
                    f"RECHAZADO — Ticket ya usado el {first_ts}"
                    if first_ts
                    else "RECHAZADO — Ticket ya usado"
                ),
                first_checked_in_at=first_ts,
                checked_in_by_name=ticket.checked_in_by_name,
                ticket=TicketOut.model_validate(ticket),
            ),
        )

    # Atomic conditional transition: emitido -> usado (prevents concurrent gate race conditions)
    now = now_lima()
    result = db.execute(
        update(Ticket)
        .where(Ticket.id == ticket.id, Ticket.status == TICKET_STATUS_ISSUED)
        .values(
            status=TICKET_STATUS_USED,
            checked_in_at=now,
            checked_in_by_user_id=validator.id,
            checked_in_by_name=validator_name,
        )
    )
    db.commit()

    refreshed = db.get(Ticket, ticket.id, populate_existing=True)
    assert refreshed is not None

    if result.rowcount != 1:
        # Lost a simultaneous race condition at the gate
        first_ts = format_ddmmyyyy_hms(refreshed.checked_in_at) if refreshed.checked_in_at else None
        _record_checkin_log(
            db,
            ticket=refreshed,
            event_id=refreshed.event_id,
            qr_code=qr_code,
            validator=validator,
            decision=CHECKIN_DECISION_REJECTED,
            reason_code=CHECKIN_REASON_ALREADY_USED,
        )
        return (
            409,
            CheckInResponse(
                valid=False,
                decision=CHECKIN_DECISION_REJECTED,
                reason_code=CHECKIN_REASON_ALREADY_USED,
                message=(
                    f"RECHAZADO — Ticket ya usado el {first_ts}"
                    if first_ts
                    else "RECHAZADO — Ticket ya usado"
                ),
                first_checked_in_at=first_ts,
                checked_in_by_name=refreshed.checked_in_by_name,
                ticket=TicketOut.model_validate(refreshed),
            ),
        )

    _record_checkin_log(
        db,
        ticket=refreshed,
        event_id=refreshed.event_id,
        qr_code=qr_code,
        validator=validator,
        decision=CHECKIN_DECISION_VALID,
        reason_code=CHECKIN_REASON_REGISTERED,
    )

    auth_client.record_audit_log(
        action="TICKET_CHECKIN",
        entity_type="ticket",
        entity_id=str(refreshed.id),
        actor_user_id=validator.id,
        actor_email=validator.email,
        actor_role=validator.role,
        details=f"Check-in VÁLIDO para ticket {refreshed.ticket_code} (evento {refreshed.event_id}, zona {refreshed.zone_name})",
        ip_address=ip_address,
    )

    return (
        200,
        CheckInResponse(
            valid=True,
            decision=CHECKIN_DECISION_VALID,
            reason_code=CHECKIN_REASON_REGISTERED,
            message="VÁLIDO — Ingreso registrado",
            first_checked_in_at=format_ddmmyyyy_hms(refreshed.checked_in_at)
            if refreshed.checked_in_at
            else None,
            checked_in_by_name=refreshed.checked_in_by_name,
            ticket=TicketOut.model_validate(refreshed),
        ),
    )


def get_event_attendance(
    db: Session,
    event_id: int,
    current_user: CurrentUser,
) -> EventAttendanceResponse:
    """Compute live attendance statistics by event & zone plus recent check-ins (RF-22)."""
    # Organizer ownership verification if the event has orders/tickets in tickets_db
    if current_user.role == ROLE_ORGANIZER:
        foreign_order = db.scalars(
            select(Order.id)
            .where(Order.event_id == event_id, Order.organizer_id != current_user.id)
            .limit(1)
        ).first()
        if foreign_order is not None:
            raise ForbiddenError("No tiene permiso para consultar la asistencia de otro organizador")

    active_tickets = list(
        db.scalars(
            select(Ticket)
            .where(
                Ticket.event_id == event_id,
                Ticket.status.in_([TICKET_STATUS_ISSUED, TICKET_STATUS_USED]),
            )
            .execution_options(populate_existing=True)
        ).all()
    )

    event_title = active_tickets[0].event_title if active_tickets else None
    if event_title is None:
        any_order = db.scalars(select(Order).where(Order.event_id == event_id).limit(1)).first()
        if any_order is not None:
            event_title = any_order.event_title

    sold_tickets = len(active_tickets)
    checked_in_tickets = sum(1 for t in active_tickets if t.status == TICKET_STATUS_USED)
    pending_tickets = sold_tickets - checked_in_tickets
    attendance_pct = round((checked_in_tickets / sold_tickets) * 100.0, 2) if sold_tickets > 0 else 0.0

    zone_buckets: dict[int, dict] = defaultdict(
        lambda: {"zone_name": "", "sold": 0, "checked_in": 0}
    )
    for ticket in active_tickets:
        bucket = zone_buckets[ticket.zone_id]
        bucket["zone_name"] = ticket.zone_name
        bucket["sold"] += 1
        if ticket.status == TICKET_STATUS_USED:
            bucket["checked_in"] += 1

    by_zone: list[ZoneAttendanceOut] = []
    for z_id, stats in sorted(zone_buckets.items()):
        z_sold = stats["sold"]
        z_in = stats["checked_in"]
        by_zone.append(
            ZoneAttendanceOut(
                zone_id=z_id,
                zone_name=stats["zone_name"],
                sold=z_sold,
                checked_in=z_in,
                pending=z_sold - z_in,
                occupancy_pct=round((z_in / z_sold) * 100.0, 2) if z_sold > 0 else 0.0,
            )
        )

    checked_in_list = [t for t in active_tickets if t.status == TICKET_STATUS_USED and t.checked_in_at]
    checked_in_list.sort(key=lambda t: to_lima(t.checked_in_at), reverse=True)
    recent_checkins = [
        RecentCheckInOut(
            ticket_code=t.ticket_code,
            attendee_name=t.attendee_name,
            zone_name=t.zone_name,
            checked_in_at=format_ddmmyyyy_hms(t.checked_in_at),
            validator_name=t.checked_in_by_name,
        )
        for t in checked_in_list[:50]
    ]

    return EventAttendanceResponse(
        event_id=event_id,
        event_title=event_title,
        sold_tickets=sold_tickets,
        checked_in_tickets=checked_in_tickets,
        pending_checkin_tickets=pending_tickets,
        attendance_pct=attendance_pct,
        by_zone=by_zone,
        recent_checkins=recent_checkins,
    )


def get_attendance_report_internal(
    db: Session,
    *,
    event_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    organizer_id: int | None = None,
) -> list[AttendanceReportRow]:
    """Provide attendee and check-in rows for Excel/PDF report exports (RF-30)."""
    stmt = (
        select(Ticket)
        .order_by(Ticket.created_at.desc(), Ticket.id.desc())
        .execution_options(populate_existing=True)
    )
    if event_id is not None:
        stmt = stmt.where(Ticket.event_id == event_id)
    if organizer_id is not None:
        stmt = stmt.where(Ticket.organizer_id == organizer_id)
    if date_from is not None:
        stmt = stmt.where(Ticket.created_at >= date_start_lima(date_from))
    if date_to is not None:
        stmt = stmt.where(Ticket.created_at <= date_end_lima(date_to))

    tickets = list(db.scalars(stmt).all())
    rows: list[AttendanceReportRow] = []
    for t in tickets:
        rows.append(
            AttendanceReportRow(
                ticket_id=t.id,
                ticket_code=t.ticket_code,
                order_id=t.order_id,
                event_id=t.event_id,
                event_title=t.event_title,
                event_start_at=to_lima(t.event_start_at),
                organizer_id=t.organizer_id,
                zone_id=t.zone_id,
                zone_name=t.zone_name,
                attendee_name=t.attendee_name,
                attendee_dni=t.attendee_dni,
                buyer_user_id=t.buyer_user_id,
                unit_price=quantize_money(t.unit_price),
                status=t.status,
                checked_in=t.status == TICKET_STATUS_USED,
                checked_in_at=to_lima(t.checked_in_at) if t.checked_in_at else None,
                checked_in_at_formatted=(
                    format_ddmmyyyy_hms(t.checked_in_at) if t.checked_in_at else None
                ),
                checked_in_by_name=t.checked_in_by_name,
                created_at=to_lima(t.created_at),
            )
        )
    return rows

"""Ticket retrieval, ownership enforcement, QR PNG and PDF rendering (RF-19, RF-20)."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clients.protocols import PaymentsClientProtocol
from app.config import ROLE_ADMIN, ROLE_ORGANIZER
from app.exceptions import ForbiddenError, NotFoundError
from app.models import Ticket
from app.security import CurrentUser
from app.utils.pdf_qr import TicketPdfData, generate_qr_png, generate_ticket_pdf


def list_my_tickets(db: Session, current_user: CurrentUser) -> list[Ticket]:
    """List all individual tickets owned by the authenticated user (RF-20)."""
    stmt = (
        select(Ticket)
        .where(Ticket.buyer_user_id == current_user.id)
        .order_by(Ticket.created_at.desc(), Ticket.id.desc())
        .execution_options(populate_existing=True)
    )
    return list(db.scalars(stmt).all())


def get_authorized_ticket(db: Session, ticket_id: int, current_user: CurrentUser) -> Ticket:
    """Fetch a ticket enforcing strict buyer isolation (BR-07) and organizer scoping."""
    ticket = db.get(Ticket, ticket_id, populate_existing=True)
    if ticket is None:
        raise NotFoundError("Ticket no encontrado")

    if current_user.role == ROLE_ADMIN:
        return ticket
    if current_user.role == ROLE_ORGANIZER:
        if ticket.organizer_id == current_user.id or ticket.buyer_user_id == current_user.id:
            return ticket
        raise ForbiddenError("No tiene permiso para acceder a tickets de eventos de otro organizador")
    if ticket.buyer_user_id != current_user.id:
        raise ForbiddenError("No tiene permiso para acceder a tickets de otro comprador")
    return ticket


def render_ticket_qr_png(db: Session, ticket_id: int, current_user: CurrentUser) -> tuple[Ticket, bytes]:
    """Generate PNG QR bytes for an authorized ticket."""
    ticket = get_authorized_ticket(db, ticket_id, current_user)
    return ticket, generate_qr_png(ticket.qr_payload)


def render_ticket_pdf(
    db: Session,
    ticket_id: int,
    current_user: CurrentUser,
    payments_client: PaymentsClientProtocol,
) -> tuple[Ticket, bytes]:
    """Generate downloadable PDF ticket with embedded QR and producer branding (RF-19)."""
    ticket = get_authorized_ticket(db, ticket_id, current_user)
    branding = payments_client.get_producer_branding()
    pdf_model = TicketPdfData(
        ticket_code=ticket.ticket_code,
        qr_payload=ticket.qr_payload,
        status=ticket.status,
        event_title=ticket.event_title,
        event_start_at=ticket.event_start_at,
        venue=ticket.venue,
        zone_name=ticket.zone_name,
        unit_price=ticket.unit_price,
        attendee_name=ticket.attendee_name,
        attendee_dni=ticket.attendee_dni,
        created_at=ticket.created_at,
    )
    return ticket, generate_ticket_pdf(pdf_model, branding)

"""HTTP router for buyer tickets portal, QR PNG image, and PDF downloads (RF-19, RF-20)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.clients.dependencies import get_payments_client
from app.clients.protocols import PaymentsClientProtocol
from app.config import ROLE_ADMIN, ROLE_BUYER, ROLE_ORGANIZER
from app.database import get_db
from app.schemas import TicketOut
from app.security import CurrentUser, require_roles
from app.services import ticket_service

router = APIRouter(prefix="/api/tickets", tags=["Tickets"])


@router.get(
    "/my",
    response_model=list[TicketOut],
    summary="Listar mis tickets QR individuales (RF-20)",
)
def list_my_tickets_endpoint(
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles(ROLE_BUYER, ROLE_ORGANIZER, ROLE_ADMIN)),
) -> list[TicketOut]:
    tickets = ticket_service.list_my_tickets(db=db, current_user=current_user)
    return [TicketOut.model_validate(t) for t in tickets]


@router.get(
    "/{ticket_id}",
    response_model=TicketOut,
    summary="Detalle de un ticket individual (propietario, admin u organizador del evento)",
)
def get_ticket_endpoint(
    ticket_id: int,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles(ROLE_BUYER, ROLE_ORGANIZER, ROLE_ADMIN)),
) -> TicketOut:
    ticket = ticket_service.get_authorized_ticket(
        db=db,
        ticket_id=ticket_id,
        current_user=current_user,
    )
    return TicketOut.model_validate(ticket)


@router.get(
    "/{ticket_id}/qr",
    summary="Imagen PNG del código QR del ticket (RF-19, RF-20)",
)
def get_ticket_qr_endpoint(
    ticket_id: int,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles(ROLE_BUYER, ROLE_ORGANIZER, ROLE_ADMIN)),
) -> Response:
    ticket, png_bytes = ticket_service.render_ticket_qr_png(
        db=db,
        ticket_id=ticket_id,
        current_user=current_user,
    )
    return Response(
        content=png_bytes,
        media_type="image/png",
        headers={"Content-Disposition": f'inline; filename="{ticket.ticket_code}.png"'},
    )


@router.get(
    "/{ticket_id}/pdf",
    summary="Descarga PDF del ticket individual con QR escaneable (RF-19)",
)
def get_ticket_pdf_endpoint(
    ticket_id: int,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles(ROLE_BUYER, ROLE_ORGANIZER, ROLE_ADMIN)),
    payments_client: PaymentsClientProtocol = Depends(get_payments_client),
) -> Response:
    ticket, pdf_bytes = ticket_service.render_ticket_pdf(
        db=db,
        ticket_id=ticket_id,
        current_user=current_user,
        payments_client=payments_client,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="ticket-{ticket.ticket_code}.pdf"'
        },
    )

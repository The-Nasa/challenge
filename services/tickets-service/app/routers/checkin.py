"""HTTP router for door QR check-in and live event attendance panel (RF-21, RF-22)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.clients.dependencies import get_auth_client
from app.clients.protocols import AuthClientProtocol
from app.config import ROLE_ADMIN, ROLE_ORGANIZER, ROLE_VALIDATOR
from app.database import get_db
from app.schemas import CheckInRequest, CheckInResponse, EventAttendanceResponse
from app.security import CurrentUser, require_roles
from app.services import checkin_service

router = APIRouter(prefix="/api/tickets", tags=["Check-In"])


@router.post(
    "/checkin",
    response_model=CheckInResponse,
    summary="Validación y check-in QR en puerta (solo validador y admin — RF-21)",
)
def checkin_ticket_endpoint(
    payload: CheckInRequest,
    request: Request,
    db: Session = Depends(get_db),
    validator: CurrentUser = Depends(require_roles(ROLE_VALIDATOR, ROLE_ADMIN)),
    auth_client: AuthClientProtocol = Depends(get_auth_client),
) -> JSONResponse:
    ip_addr = request.client.host if request.client else None
    http_status, result = checkin_service.perform_checkin(
        db=db,
        payload=payload,
        validator=validator,
        auth_client=auth_client,
        ip_address=ip_addr,
    )
    return JSONResponse(status_code=http_status, content=result.model_dump(mode="json"))


@router.get(
    "/events/{event_id}/attendance",
    response_model=EventAttendanceResponse,
    summary="Panel de asistencia en vivo por evento y ocupación por zona (RF-22)",
)
def event_attendance_endpoint(
    event_id: int,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles(ROLE_VALIDATOR, ROLE_ADMIN, ROLE_ORGANIZER)),
) -> EventAttendanceResponse:
    return checkin_service.get_event_attendance(
        db=db,
        event_id=event_id,
        current_user=current_user,
    )

"""Zone / locality management endpoints (RF-10, RF-12)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.clients.auth_client import AuthClientProtocol
from app.database import get_db
from app.dependencies import AuthenticatedUser, get_auth_client, require_roles
from app.schemas import MessageResponse, ZoneCreate, ZoneOut, ZoneUpdate
from app.services import zone_service

router = APIRouter(prefix="/api/events", tags=["Zonas"])


@router.post(
    "/{event_id}/zones",
    response_model=ZoneOut,
    status_code=status.HTTP_201_CREATED,
    summary="Agregar zona/localidad al evento (RF-10)",
)
def create_zone(
    event_id: int,
    payload: ZoneCreate,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(require_roles("admin", "organizador")),
    auth_client: AuthClientProtocol = Depends(get_auth_client),
) -> ZoneOut:
    zone = zone_service.create_zone(db, event_id, payload, current_user, auth_client)
    return ZoneOut.model_validate(zone)


@router.put(
    "/{event_id}/zones/{zone_id}",
    response_model=ZoneOut,
    summary="Editar zona y precio sin afectar órdenes ya emitidas (RF-10, RF-12)",
)
def update_zone(
    event_id: int,
    zone_id: int,
    payload: ZoneUpdate,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(require_roles("admin", "organizador")),
    auth_client: AuthClientProtocol = Depends(get_auth_client),
) -> ZoneOut:
    zone = zone_service.update_zone(db, event_id, zone_id, payload, current_user, auth_client)
    return ZoneOut.model_validate(zone)


@router.delete(
    "/{event_id}/zones/{zone_id}",
    response_model=MessageResponse,
    summary="Eliminar zona si no tiene entradas vendidas/reservadas (RF-10)",
)
def delete_zone(
    event_id: int,
    zone_id: int,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(require_roles("admin", "organizador")),
    auth_client: AuthClientProtocol = Depends(get_auth_client),
) -> MessageResponse:
    result = zone_service.delete_zone(db, event_id, zone_id, current_user, auth_client)
    return MessageResponse(**result)

"""Authenticated event management endpoints (RF-09, RF-11, RF-13)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.clients.auth_client import AuthClientProtocol
from app.config import Settings, get_settings
from app.database import get_db
from app.dependencies import AuthenticatedUser, get_auth_client, require_roles
from app.schemas import (
    EventCreate,
    EventOut,
    EventStatusUpdate,
    EventUpdate,
    MessageResponse,
)
from app.services import event_service

router = APIRouter(prefix="/api/events", tags=["Gestión de Eventos"])


@router.get(
    "",
    response_model=list[EventOut],
    summary="Listar eventos autenticados según rol (admin todos, organizador propios, validador activos)",
)
def list_events(
    status_filter: str | None = Query(default=None, alias="status"),
    category: str | None = Query(default=None),
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(require_roles("admin", "organizador", "validador")),
) -> list[EventOut]:
    events = event_service.list_managed_events(
        db,
        current_user,
        status=status_filter,
        category=category,
        search=search,
    )
    return [EventOut.model_validate(ev) for ev in events]


@router.post(
    "",
    response_model=EventOut,
    status_code=status.HTTP_201_CREATED,
    summary="Crear nuevo evento (admin, organizador — RF-09)",
)
def create_event(
    payload: EventCreate,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(require_roles("admin", "organizador")),
    auth_client: AuthClientProtocol = Depends(get_auth_client),
) -> EventOut:
    event = event_service.create_event(db, payload, current_user, auth_client)
    return EventOut.model_validate(event)


@router.get(
    "/{event_id}",
    response_model=EventOut,
    summary="Detalle autenticado de evento",
)
def get_event(
    event_id: int,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(require_roles("admin", "organizador", "validador")),
) -> EventOut:
    event = event_service.get_managed_event(db, event_id, current_user)
    return EventOut.model_validate(event)


@router.put(
    "/{event_id}",
    response_model=EventOut,
    summary="Actualizar datos del evento (admin, organizador propietario — RF-09)",
)
def update_event(
    event_id: int,
    payload: EventUpdate,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(require_roles("admin", "organizador")),
    auth_client: AuthClientProtocol = Depends(get_auth_client),
) -> EventOut:
    event = event_service.update_event(db, event_id, payload, current_user, auth_client)
    return EventOut.model_validate(event)


@router.delete(
    "/{event_id}",
    response_model=MessageResponse,
    summary="Eliminar evento si no tiene entradas vendidas ni reservadas (RF-13)",
)
def delete_event(
    event_id: int,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(require_roles("admin", "organizador")),
    auth_client: AuthClientProtocol = Depends(get_auth_client),
) -> MessageResponse:
    result = event_service.delete_event(db, event_id, current_user, auth_client)
    return MessageResponse(**result)


@router.patch(
    "/{event_id}/status",
    response_model=EventOut,
    summary="Cambiar estado del evento (RF-11)",
)
def update_event_status(
    event_id: int,
    payload: EventStatusUpdate,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(require_roles("admin", "organizador")),
    auth_client: AuthClientProtocol = Depends(get_auth_client),
) -> EventOut:
    event = event_service.update_event_status(db, event_id, payload, current_user, auth_client)
    return EventOut.model_validate(event)


@router.post(
    "/{event_id}/cover",
    response_model=EventOut,
    summary="Subir imagen de portada (PNG/JPEG/WEBP, RF-09)",
)
async def upload_cover(
    event_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(require_roles("admin", "organizador")),
    settings: Settings = Depends(get_settings),
    auth_client: AuthClientProtocol = Depends(get_auth_client),
) -> EventOut:
    # Read up to max_upload_size_bytes + 1 to enforce size limit without unbounded memory use
    file_bytes = await file.read(settings.max_upload_size_bytes + 1)
    event = event_service.upload_event_cover(
        db,
        event_id,
        file_bytes,
        current_user,
        settings,
        auth_client,
    )
    return EventOut.model_validate(event)

"""Internal inter-service endpoints protected by X-Internal-Token."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.clients.auth_client import AuthClientProtocol
from app.database import get_db
from app.dependencies import get_auth_client, verify_internal_token
from app.schemas import (
    CapacityActionRequest,
    CapacityActionResponse,
    EventOut,
    InternalEventsSummaryOut,
    InternalZoneSnapshotOut,
)
from app.services import capacity_service

router = APIRouter(
    prefix="/api/events/internal",
    tags=["Interno"],
    dependencies=[Depends(verify_internal_token)],
)


@router.get(
    "/events/{event_id}",
    response_model=EventOut,
    summary="Snapshot interno de evento y zonas",
)
def internal_get_event(
    event_id: int,
    db: Session = Depends(get_db),
) -> EventOut:
    event = capacity_service.get_internal_event(db, event_id)
    return EventOut.model_validate(event)


@router.get(
    "/zones/{zone_id}",
    response_model=InternalZoneSnapshotOut,
    summary="Snapshot interno de zona y evento padre",
)
def internal_get_zone(
    zone_id: int,
    db: Session = Depends(get_db),
) -> InternalZoneSnapshotOut:
    return capacity_service.get_internal_zone_snapshot(db, zone_id)


@router.post(
    "/zones/{zone_id}/reserve",
    response_model=CapacityActionResponse,
    summary="Reserva atómica de aforo y sincronización automática de agotado",
)
def internal_reserve_zone(
    zone_id: int,
    payload: CapacityActionRequest,
    db: Session = Depends(get_db),
    auth_client: AuthClientProtocol = Depends(get_auth_client),
) -> CapacityActionResponse:
    return capacity_service.reserve_zone_capacity(db, zone_id, payload, auth_client)


@router.post(
    "/zones/{zone_id}/confirm-sale",
    response_model=CapacityActionResponse,
    summary="Confirmar venta moviendo cupos de reservados a vendidos",
)
def internal_confirm_sale(
    zone_id: int,
    payload: CapacityActionRequest,
    db: Session = Depends(get_db),
) -> CapacityActionResponse:
    return capacity_service.confirm_zone_sale(db, zone_id, payload)


@router.post(
    "/zones/{zone_id}/release",
    response_model=CapacityActionResponse,
    summary="Liberar cupos por expiración, cancelación o reembolso (si evento no finalizado)",
)
def internal_release_zone(
    zone_id: int,
    payload: CapacityActionRequest,
    db: Session = Depends(get_db),
    auth_client: AuthClientProtocol = Depends(get_auth_client),
) -> CapacityActionResponse:
    return capacity_service.release_zone_capacity(db, zone_id, payload, auth_client)


@router.get(
    "/summary",
    response_model=InternalEventsSummaryOut,
    summary="Resumen agregado de eventos y ocupación para dashboard KPIs",
)
def internal_summary(
    organizer_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
) -> InternalEventsSummaryOut:
    return capacity_service.get_internal_summary(db, organizer_id=organizer_id)

"""Internal service-to-service HTTP endpoints protected by X-Internal-Token."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.clients.dependencies import get_auth_client, get_events_client
from app.clients.protocols import AuthClientProtocol, EventsClientProtocol
from app.database import get_db
from app.schemas import (
    AttendanceReportRow,
    ConfirmPaymentInternalRequest,
    OrderOut,
    RefundOrderInternalRequest,
    RefundOrderInternalResponse,
)
from app.security import verify_internal_token
from app.services import checkin_service, order_service

router = APIRouter(
    prefix="/api/tickets/internal",
    tags=["Interno"],
    dependencies=[Depends(verify_internal_token)],
)


@router.get(
    "/orders/{order_id}",
    response_model=OrderOut,
    summary="Consulta interna de orden para registro de pago",
)
def get_order_internal_endpoint(
    order_id: int,
    db: Session = Depends(get_db),
    events_client: EventsClientProtocol = Depends(get_events_client),
) -> OrderOut:
    order = order_service.get_order_internal(db=db, order_id=order_id, events_client=events_client)
    return OrderOut.model_validate(order)


@router.post(
    "/orders/{order_id}/confirm-payment",
    response_model=OrderOut,
    summary="Confirmar pago, consolidar venta y emitir tickets QR únicos (RF-18)",
)
def confirm_payment_internal_endpoint(
    order_id: int,
    payload: ConfirmPaymentInternalRequest,
    db: Session = Depends(get_db),
    events_client: EventsClientProtocol = Depends(get_events_client),
    auth_client: AuthClientProtocol = Depends(get_auth_client),
) -> OrderOut:
    order = order_service.confirm_payment_internal(
        db=db,
        order_id=order_id,
        payload=payload,
        events_client=events_client,
        auth_client=auth_client,
    )
    return OrderOut.model_validate(order)


@router.post(
    "/orders/{order_id}/refund",
    response_model=RefundOrderInternalResponse,
    summary="Reembolsar orden, invalidar tickets QR y liberar cupos en events-service (RF-26)",
)
def refund_order_internal_endpoint(
    order_id: int,
    payload: RefundOrderInternalRequest,
    db: Session = Depends(get_db),
    events_client: EventsClientProtocol = Depends(get_events_client),
    auth_client: AuthClientProtocol = Depends(get_auth_client),
) -> RefundOrderInternalResponse:
    return order_service.refund_order_internal(
        db=db,
        order_id=order_id,
        payload=payload,
        events_client=events_client,
        auth_client=auth_client,
    )


@router.get(
    "/attendance-report",
    response_model=list[AttendanceReportRow],
    summary="Datos de asistentes y check-in para exportación de reportes (RF-30)",
)
def attendance_report_internal_endpoint(
    event_id: int | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    organizer_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[AttendanceReportRow]:
    return checkin_service.get_attendance_report_internal(
        db=db,
        event_id=event_id,
        date_from=date_from,
        date_to=date_to,
        organizer_id=organizer_id,
    )

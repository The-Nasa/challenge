"""HTTP router for purchase orders, reservations, expiration, and cancellation."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.clients.dependencies import get_auth_client, get_events_client, get_payments_client
from app.clients.protocols import (
    AuthClientProtocol,
    EventsClientProtocol,
    PaymentsClientProtocol,
)
from app.config import ROLE_ADMIN, ROLE_BUYER, ROLE_ORGANIZER
from app.database import get_db
from app.schemas import ExpireStaleResponse, OrderCreateRequest, OrderOut
from app.security import CurrentUser, get_current_user, require_roles
from app.services import order_service

router = APIRouter(prefix="/api/tickets/orders", tags=["Órdenes"])


@router.post(
    "",
    response_model=OrderOut,
    status_code=status.HTTP_201_CREATED,
    summary="Crear orden con reserva atómica de aforo por 15 minutos (RF-15, RF-16)",
)
def create_order_endpoint(
    payload: OrderCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles(ROLE_BUYER, ROLE_ORGANIZER, ROLE_ADMIN)),
    events_client: EventsClientProtocol = Depends(get_events_client),
    payments_client: PaymentsClientProtocol = Depends(get_payments_client),
    auth_client: AuthClientProtocol = Depends(get_auth_client),
) -> OrderOut:
    ip_addr = request.client.host if request.client else None
    order = order_service.create_order(
        db=db,
        payload=payload,
        current_user=current_user,
        events_client=events_client,
        payments_client=payments_client,
        auth_client=auth_client,
        ip_address=ip_addr,
    )
    return OrderOut.model_validate(order)


@router.get(
    "",
    response_model=list[OrderOut],
    summary="Listar órdenes (admin todas, organizador de sus eventos)",
)
def list_orders_endpoint(
    event_id: int | None = Query(default=None),
    order_status: str | None = Query(default=None, alias="status"),
    buyer_user_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles(ROLE_ADMIN, ROLE_ORGANIZER)),
    events_client: EventsClientProtocol = Depends(get_events_client),
) -> list[OrderOut]:
    orders = order_service.list_orders(
        db=db,
        current_user=current_user,
        events_client=events_client,
        event_id=event_id,
        status=order_status,
        buyer_user_id=buyer_user_id,
    )
    return [OrderOut.model_validate(o) for o in orders]


@router.get(
    "/my",
    response_model=list[OrderOut],
    summary="Mis órdenes de compra y estado actual (RF-20)",
)
def list_my_orders_endpoint(
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles(ROLE_BUYER, ROLE_ORGANIZER, ROLE_ADMIN)),
    events_client: EventsClientProtocol = Depends(get_events_client),
) -> list[OrderOut]:
    orders = order_service.list_my_orders(
        db=db,
        current_user=current_user,
        events_client=events_client,
    )
    return [OrderOut.model_validate(o) for o in orders]


@router.post(
    "/expire-stale",
    response_model=ExpireStaleResponse,
    summary="Expirar reservas vencidas (>15 min) y liberar cupos en events-service (RF-17)",
)
def expire_stale_orders_endpoint(
    db: Session = Depends(get_db),
    _current_user: CurrentUser = Depends(get_current_user),
    events_client: EventsClientProtocol = Depends(get_events_client),
) -> ExpireStaleResponse:
    return order_service.expire_stale_orders(db=db, events_client=events_client)


@router.get(
    "/{order_id}",
    response_model=OrderOut,
    summary="Obtener detalle de orden (propietario, admin u organizador del evento)",
)
def get_order_endpoint(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles(ROLE_BUYER, ROLE_ORGANIZER, ROLE_ADMIN)),
    events_client: EventsClientProtocol = Depends(get_events_client),
) -> OrderOut:
    order = order_service.get_order_detail(
        db=db,
        order_id=order_id,
        current_user=current_user,
        events_client=events_client,
    )
    return OrderOut.model_validate(order)


@router.post(
    "/{order_id}/cancel",
    response_model=OrderOut,
    summary="Cancelar orden pendiente_pago y liberar cupos inmediatamente (RF-17)",
)
def cancel_order_endpoint(
    order_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles(ROLE_BUYER, ROLE_ORGANIZER, ROLE_ADMIN)),
    events_client: EventsClientProtocol = Depends(get_events_client),
    auth_client: AuthClientProtocol = Depends(get_auth_client),
) -> OrderOut:
    ip_addr = request.client.host if request.client else None
    order = order_service.cancel_order(
        db=db,
        order_id=order_id,
        current_user=current_user,
        events_client=events_client,
        auth_client=auth_client,
        ip_address=ip_addr,
    )
    return OrderOut.model_validate(order)

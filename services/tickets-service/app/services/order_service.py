"""Order lifecycle domain service (RF-15, RF-16, RF-17, RF-18, RF-20, RF-26)."""
from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select, update
from sqlalchemy.orm import Session, selectinload

from app.clients.protocols import (
    AuthClientProtocol,
    EventsClientProtocol,
    PaymentsClientProtocol,
)
from app.config import (
    ORDER_STATUS_CANCELLED,
    ORDER_STATUS_EXPIRED,
    ORDER_STATUS_PAID,
    ORDER_STATUS_PENDING,
    ORDER_STATUS_REFUNDED,
    ROLE_ADMIN,
    ROLE_ORGANIZER,
    TICKET_STATUS_ISSUED,
    TICKET_STATUS_REFUNDED,
    load_settings,
)
from app.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.logging_utils import log_json
from app.models import Order, Ticket
from app.schemas import (
    ConfirmPaymentInternalRequest,
    ExpireStaleResponse,
    OrderCreateRequest,
    RefundOrderInternalRequest,
    RefundOrderInternalResponse,
)
from app.security import CurrentUser
from app.utils.codes import generate_order_code, generate_ticket_code
from app.utils.time_utils import now_lima, quantize_money, to_lima


def _expire_single_order_if_stale(
    db: Session,
    order: Order,
    events_client: EventsClientProtocol,
) -> bool:
    """Atomically expire a single pending order if past expires_at and release capacity."""
    now = now_lima()
    if order.status != ORDER_STATUS_PENDING or to_lima(order.expires_at) > now:
        return False

    result = db.execute(
        update(Order)
        .where(Order.id == order.id, Order.status == ORDER_STATUS_PENDING)
        .values(status=ORDER_STATUS_EXPIRED, updated_at=now)
    )
    db.commit()
    if result.rowcount != 1:
        return False

    try:
        events_client.release_capacity(
            zone_id=order.zone_id,
            quantity=order.quantity,
            order_id=order.id,
            source="reservation_expired",
        )
    except Exception as exc:
        log_json(
            "WARNING",
            "expired_order_release_failed",
            order_id=order.id,
            zone_id=order.zone_id,
            error=str(exc),
        )
    return True


def expire_stale_orders(
    db: Session,
    events_client: EventsClientProtocol,
    *,
    zone_id: int | None = None,
) -> ExpireStaleResponse:
    """Expire all pending orders whose 15-minute reservation window elapsed (RF-17)."""
    now = now_lima()
    stmt = select(Order).where(
        Order.status == ORDER_STATUS_PENDING,
        Order.expires_at <= now,
    )
    if zone_id is not None:
        stmt = stmt.where(Order.zone_id == zone_id)

    candidates = list(db.scalars(stmt).all())
    expired_ids: list[int] = []
    released_seats = 0

    for order in candidates:
        if _expire_single_order_if_stale(db, order, events_client):
            expired_ids.append(order.id)
            released_seats += order.quantity

    return ExpireStaleResponse(
        expired_orders_count=len(expired_ids),
        released_seats_count=released_seats,
        expired_order_ids=expired_ids,
    )


def create_order(
    db: Session,
    payload: OrderCreateRequest,
    current_user: CurrentUser,
    events_client: EventsClientProtocol,
    payments_client: PaymentsClientProtocol,
    auth_client: AuthClientProtocol,
    ip_address: str | None = None,
) -> Order:
    """Create a pending_pago order with atomic seat reservation and 15-min TTL (RF-15, RF-16)."""
    # 1. Free any stale reservations in this zone first so expired seats become immediately available
    expire_stale_orders(db, events_client, zone_id=payload.zone_id)

    # 2. Fetch zone + parent event snapshot
    snapshot = events_client.get_zone_snapshot(payload.zone_id)
    if snapshot.event_id != payload.event_id:
        raise BadRequestError("La zona seleccionada no pertenece al evento indicado")
    if snapshot.event_status != "publicado":
        raise ConflictError("El evento no se encuentra publicado o ya está agotado")
    if payload.quantity > snapshot.max_per_order:
        raise BadRequestError(
            f"La cantidad máxima permitida por compra en esta zona es {snapshot.max_per_order}"
        )

    # 3. Compute immutable monetary snapshot & optional coupon preview
    subtotal = quantize_money(snapshot.unit_price * payload.quantity)
    discount = Decimal("0.00")
    normalized_coupon: str | None = None

    if payload.coupon_code:
        normalized_coupon = payload.coupon_code.strip().upper()
        preview = payments_client.preview_coupon(
            code=normalized_coupon,
            subtotal=subtotal,
            event_id=snapshot.event_id,
        )
        discount = min(subtotal, max(Decimal("0.00"), quantize_money(preview.discount_amount)))

    total_amount = quantize_money(subtotal - discount)

    # 4. Atomically reserve seats in events-service (raises 409 on oversell)
    events_client.reserve_capacity(zone_id=snapshot.zone_id, quantity=payload.quantity)

    # 5. Persist order locally; compensate by releasing capacity if DB insert fails
    cfg = load_settings()
    now = now_lima()
    expires_at = now + timedelta(minutes=cfg.reservation_ttl_minutes)
    attendee_name = payload.attendee_name or current_user.full_name or current_user.email

    order = Order(
        order_code=generate_order_code(now),
        buyer_user_id=current_user.id,
        buyer_name=current_user.full_name or current_user.email,
        buyer_email=current_user.email,
        attendee_name=attendee_name,
        attendee_dni=payload.attendee_dni,
        event_id=snapshot.event_id,
        organizer_id=snapshot.organizer_id,
        event_title=snapshot.event_title,
        event_start_at=snapshot.event_start_at,
        venue=snapshot.venue,
        city=snapshot.city,
        zone_id=snapshot.zone_id,
        zone_name=snapshot.zone_name,
        quantity=payload.quantity,
        unit_price=snapshot.unit_price,
        subtotal_amount=subtotal,
        coupon_code=normalized_coupon,
        discount_amount=discount,
        total_amount=total_amount,
        status=ORDER_STATUS_PENDING,
        expires_at=expires_at,
        created_at=now,
        updated_at=now,
    )

    try:
        db.add(order)
        db.commit()
        db.refresh(order)
    except Exception as exc:
        db.rollback()
        log_json(
            "ERROR",
            "order_insert_failed_compensating_release",
            zone_id=snapshot.zone_id,
            quantity=payload.quantity,
            error=str(exc),
        )
        try:
            events_client.release_capacity(
                zone_id=snapshot.zone_id,
                quantity=payload.quantity,
                order_id=None,
                source="reservation_cancelled",
            )
        except Exception as comp_exc:
            log_json("ERROR", "compensation_release_failed", error=str(comp_exc))
        raise

    auth_client.record_audit_log(
        action="ORDER_CREATED",
        entity_type="order",
        entity_id=str(order.id),
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        actor_role=current_user.role,
        details=f"Orden {order.order_code} creada por {order.quantity} entrada(s) en {order.zone_name}",
        ip_address=ip_address,
    )
    return _load_order_with_tickets(db, order.id)


def _load_order_with_tickets(db: Session, order_id: int) -> Order:
    stmt = (
        select(Order)
        .options(selectinload(Order.tickets))
        .where(Order.id == order_id)
        .execution_options(populate_existing=True)
    )
    order = db.scalars(stmt).first()
    if order is None:
        raise NotFoundError("Orden no encontrada")
    return order


def list_orders(
    db: Session,
    current_user: CurrentUser,
    events_client: EventsClientProtocol,
    *,
    event_id: int | None = None,
    status: str | None = None,
    buyer_user_id: int | None = None,
) -> list[Order]:
    """List orders for admin (all) or organizer (only their events)."""
    expire_stale_orders(db, events_client)

    stmt = (
        select(Order)
        .options(selectinload(Order.tickets))
        .order_by(Order.created_at.desc())
        .execution_options(populate_existing=True)
    )
    if current_user.role == ROLE_ORGANIZER:
        stmt = stmt.where(Order.organizer_id == current_user.id)
    elif current_user.role != ROLE_ADMIN:
        raise ForbiddenError("Solo administradores y organizadores pueden listar órdenes globales")

    if event_id is not None:
        stmt = stmt.where(Order.event_id == event_id)
    if status:
        stmt = stmt.where(Order.status == status)
    if buyer_user_id is not None:
        stmt = stmt.where(Order.buyer_user_id == buyer_user_id)

    return list(db.scalars(stmt).all())


def list_my_orders(
    db: Session,
    current_user: CurrentUser,
    events_client: EventsClientProtocol,
) -> list[Order]:
    """Return orders belonging exclusively to the authenticated buyer (RF-20)."""
    expire_stale_orders(db, events_client)
    stmt = (
        select(Order)
        .options(selectinload(Order.tickets))
        .where(Order.buyer_user_id == current_user.id)
        .order_by(Order.created_at.desc())
        .execution_options(populate_existing=True)
    )
    return list(db.scalars(stmt).all())


def get_order_detail(
    db: Session,
    order_id: int,
    current_user: CurrentUser,
    events_client: EventsClientProtocol,
) -> Order:
    """Return order detail enforcing strict buyer isolation and organizer scoping."""
    order = _load_order_with_tickets(db, order_id)
    if _expire_single_order_if_stale(db, order, events_client):
        order = _load_order_with_tickets(db, order_id)

    if current_user.role == ROLE_ADMIN:
        return order
    if current_user.role == ROLE_ORGANIZER:
        if order.organizer_id == current_user.id or order.buyer_user_id == current_user.id:
            return order
        raise ForbiddenError("No tiene permiso para ver órdenes de eventos de otro organizador")
    if order.buyer_user_id != current_user.id:
        raise ForbiddenError("No tiene permiso para acceder a órdenes de otro comprador")
    return order


def cancel_order(
    db: Session,
    order_id: int,
    current_user: CurrentUser,
    events_client: EventsClientProtocol,
    auth_client: AuthClientProtocol,
    ip_address: str | None = None,
) -> Order:
    """Cancel a pendiente_pago order and release seats immediately in events-service (RF-17)."""
    order = _load_order_with_tickets(db, order_id)

    is_owner = order.buyer_user_id == current_user.id
    if current_user.role != ROLE_ADMIN and not is_owner:
        raise ForbiddenError("No tiene permiso para cancelar esta orden")

    if _expire_single_order_if_stale(db, order, events_client):
        raise ConflictError("La orden ya expiró y sus cupos fueron liberados")

    now = now_lima()
    result = db.execute(
        update(Order)
        .where(Order.id == order.id, Order.status == ORDER_STATUS_PENDING)
        .values(status=ORDER_STATUS_CANCELLED, updated_at=now)
    )
    db.commit()

    if result.rowcount != 1:
        raise ConflictError("Solo se pueden cancelar órdenes en estado pendiente_pago")

    events_client.release_capacity(
        zone_id=order.zone_id,
        quantity=order.quantity,
        order_id=order.id,
        source="reservation_cancelled",
    )

    auth_client.record_audit_log(
        action="ORDER_CANCELLED",
        entity_type="order",
        entity_id=str(order.id),
        actor_user_id=current_user.id,
        actor_email=current_user.email,
        actor_role=current_user.role,
        details=f"Orden {order.order_code} cancelada; {order.quantity} cupo(s) liberado(s)",
        ip_address=ip_address,
    )
    return _load_order_with_tickets(db, order.id)


def get_order_internal(
    db: Session,
    order_id: int,
    events_client: EventsClientProtocol,
) -> Order:
    """Internal lookup of an order snapshot for payment validation."""
    order = _load_order_with_tickets(db, order_id)
    if _expire_single_order_if_stale(db, order, events_client):
        order = _load_order_with_tickets(db, order_id)
    return order


def confirm_payment_internal(
    db: Session,
    order_id: int,
    payload: ConfirmPaymentInternalRequest,
    events_client: EventsClientProtocol,
    auth_client: AuthClientProtocol,
) -> Order:
    """Confirm payment, finalize capacity sale, and issue unique QR tickets (RF-18)."""
    order = _load_order_with_tickets(db, order_id)
    if _expire_single_order_if_stale(db, order, events_client):
        raise ConflictError("La reserva expiró")

    if order.status != ORDER_STATUS_PENDING:
        raise ConflictError(f"La orden no puede confirmarse en estado '{order.status}'")

    # Allow final coupon/discount sync from payments-analytics-service before locking order as paid
    if payload.coupon_code is not None:
        cleaned_coupon = payload.coupon_code.strip().upper()
        order.coupon_code = cleaned_coupon if cleaned_coupon else None
    if payload.discount_amount is not None:
        bounded_discount = min(
            quantize_money(order.subtotal_amount),
            max(Decimal("0.00"), quantize_money(payload.discount_amount)),
        )
        order.discount_amount = bounded_discount
        order.total_amount = quantize_money(order.subtotal_amount - bounded_discount)

    expected_total = quantize_money(order.total_amount)
    paid_amount = quantize_money(payload.paid_amount)
    if paid_amount != expected_total:
        raise BadRequestError(
            f"El monto pagado (S/ {paid_amount:.2f}) no coincide con el total de la orden (S/ {expected_total:.2f})"
        )

    # Confirm reserved -> sold capacity in events-service
    events_client.confirm_sale(zone_id=order.zone_id, quantity=order.quantity, order_id=order.id)

    now = now_lima()
    result = db.execute(
        update(Order)
        .where(Order.id == order.id, Order.status == ORDER_STATUS_PENDING)
        .values(
            status=ORDER_STATUS_PAID,
            payment_id=payload.payment_id,
            coupon_code=order.coupon_code,
            discount_amount=order.discount_amount,
            total_amount=order.total_amount,
            paid_at=now,
            updated_at=now,
        )
    )
    if result.rowcount != 1:
        db.rollback()
        raise ConflictError("La orden ya fue procesada por otra transacción")

    # Emit one unique ticket with unique alphanumeric code + QR payload per seat
    issued_codes: list[str] = []
    for _ in range(order.quantity):
        code = generate_ticket_code()
        ticket = Ticket(
            order_id=order.id,
            buyer_user_id=order.buyer_user_id,
            event_id=order.event_id,
            organizer_id=order.organizer_id,
            event_title=order.event_title,
            event_start_at=order.event_start_at,
            venue=order.venue,
            zone_id=order.zone_id,
            zone_name=order.zone_name,
            attendee_name=order.attendee_name,
            attendee_dni=order.attendee_dni,
            unit_price=order.unit_price,
            ticket_code=code,
            qr_payload=code,
            status=TICKET_STATUS_ISSUED,
            created_at=now,
        )
        db.add(ticket)
        issued_codes.append(code)

    db.commit()

    auth_client.record_audit_log(
        action="TICKETS_ISSUED",
        entity_type="order",
        entity_id=str(order.id),
        actor_user_id=order.buyer_user_id,
        actor_email=order.buyer_email,
        details=f"Emitidos {len(issued_codes)} tickets para orden {order.order_code}: {', '.join(issued_codes)}",
    )
    return _load_order_with_tickets(db, order.id)


def refund_order_internal(
    db: Session,
    order_id: int,
    payload: RefundOrderInternalRequest,
    events_client: EventsClientProtocol,
    auth_client: AuthClientProtocol,
) -> RefundOrderInternalResponse:
    """Refund a paid order, invalidate all QR tickets, and release seats if event not finished (RF-26)."""
    order = _load_order_with_tickets(db, order_id)
    if order.status == ORDER_STATUS_REFUNDED:
        raise ConflictError("La orden ya fue reembolsada")
    if order.status != ORDER_STATUS_PAID:
        raise ConflictError(
            f"Solo se pueden reembolsar órdenes pagadas (estado actual: {order.status})"
        )

    now = now_lima()
    db.execute(
        update(Order)
        .where(Order.id == order.id)
        .values(status=ORDER_STATUS_REFUNDED, updated_at=now)
    )
    tickets_result = db.execute(
        update(Ticket)
        .where(Ticket.order_id == order.id)
        .values(status=TICKET_STATUS_REFUNDED)
    )
    invalidated_count = int(tickets_result.rowcount or len(order.tickets))
    db.commit()

    release_res = events_client.release_capacity(
        zone_id=order.zone_id,
        quantity=order.quantity,
        order_id=order.id,
        source="refund",
    )

    auth_client.record_audit_log(
        action="ORDER_REFUNDED",
        entity_type="order",
        entity_id=str(order.id),
        actor_user_id=payload.refunded_by_user_id,
        details=(
            f"Orden {order.order_code} reembolsada ({invalidated_count} tickets invalidados, "
            f"aforo_liberado={release_res.released}). Motivo: {payload.reason}"
        ),
    )

    return RefundOrderInternalResponse(
        order_id=order.id,
        status=ORDER_STATUS_REFUNDED,
        invalidated_tickets_count=invalidated_count,
        capacity_released=release_res.released,
        release_reason=release_res.reason,
    )

"""SQLAlchemy ORM models exclusively owned by tickets-service (tickets_db)."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.config import ORDER_STATUS_PENDING, TICKET_STATUS_ISSUED
from app.database import Base
from app.utils.time_utils import now_lima


class Order(Base):
    """Purchase order with 15-minute reservation TTL and immutable event/zone/price snapshots."""

    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint("quantity >= 1", name="ck_orders_quantity_positive"),
        Index("ix_orders_buyer_user_id", "buyer_user_id"),
        Index("ix_orders_event_id", "event_id"),
        Index("ix_orders_status_expires", "status", "expires_at"),
        Index("ix_orders_order_code", "order_code", unique=True),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_code: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    buyer_user_id: Mapped[int] = mapped_column(Integer, nullable=False)
    buyer_name: Mapped[str] = mapped_column(String(150), nullable=False)
    buyer_email: Mapped[str] = mapped_column(String(180), nullable=False)
    attendee_name: Mapped[str] = mapped_column(String(150), nullable=False)
    attendee_dni: Mapped[str | None] = mapped_column(String(8), nullable=True)

    # Immutable snapshots (RF-12: future zone price changes never alter existing orders)
    event_id: Mapped[int] = mapped_column(Integer, nullable=False)
    organizer_id: Mapped[int] = mapped_column(Integer, nullable=False)
    event_title: Mapped[str] = mapped_column(String(180), nullable=False)
    event_start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    venue: Mapped[str] = mapped_column(String(160), nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    zone_id: Mapped[int] = mapped_column(Integer, nullable=False)
    zone_name: Mapped[str] = mapped_column(String(80), nullable=False)

    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    subtotal_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    coupon_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    discount_amount: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=Decimal("0.00")
    )
    total_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)

    status: Mapped[str] = mapped_column(String(20), nullable=False, default=ORDER_STATUS_PENDING)
    payment_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=now_lima
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=now_lima, onupdate=now_lima
    )

    tickets: Mapped[list[Ticket]] = relationship(
        "Ticket",
        back_populates="order",
        cascade="all, delete-orphan",
        order_by="Ticket.id",
    )


class Ticket(Base):
    """Individual issued ticket with unique alphanumeric code and QR payload."""

    __tablename__ = "tickets"
    __table_args__ = (
        Index("ix_tickets_qr_payload", "qr_payload", unique=True),
        Index("ix_tickets_ticket_code", "ticket_code", unique=True),
        Index("ix_tickets_order_id", "order_id"),
        Index("ix_tickets_buyer_user_id", "buyer_user_id"),
        Index("ix_tickets_event_status", "event_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False
    )
    buyer_user_id: Mapped[int] = mapped_column(Integer, nullable=False)
    event_id: Mapped[int] = mapped_column(Integer, nullable=False)
    organizer_id: Mapped[int] = mapped_column(Integer, nullable=False)
    event_title: Mapped[str] = mapped_column(String(180), nullable=False)
    event_start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    venue: Mapped[str] = mapped_column(String(160), nullable=False)
    zone_id: Mapped[int] = mapped_column(Integer, nullable=False)
    zone_name: Mapped[str] = mapped_column(String(80), nullable=False)
    attendee_name: Mapped[str] = mapped_column(String(150), nullable=False)
    attendee_dni: Mapped[str | None] = mapped_column(String(8), nullable=True)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)

    ticket_code: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    qr_payload: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default=TICKET_STATUS_ISSUED)
    checked_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    checked_in_by_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    checked_in_by_name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=now_lima
    )

    order: Mapped[Order] = relationship("Order", back_populates="tickets")


class CheckInLog(Base):
    """Immutable audit log of every door validation / check-in attempt."""

    __tablename__ = "checkin_logs"
    __table_args__ = (
        Index("ix_checkin_logs_event_scanned", "event_id", "scanned_at"),
        Index("ix_checkin_logs_ticket_id", "ticket_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticket_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("tickets.id", ondelete="SET NULL"), nullable=True
    )
    event_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    qr_code: Mapped[str] = mapped_column(String(128), nullable=False)
    validator_user_id: Mapped[int] = mapped_column(Integer, nullable=False)
    validator_name: Mapped[str] = mapped_column(String(150), nullable=False)
    decision: Mapped[str] = mapped_column(String(20), nullable=False)
    reason_code: Mapped[str] = mapped_column(String(30), nullable=False)
    scanned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=now_lima
    )

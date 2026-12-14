"""SQLAlchemy ORM models exclusively owned by events-service (events_db)."""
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
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.utils.time_utils import now_lima

EVENT_CATEGORIES = ("concierto", "conferencia", "teatro", "deporte", "feria")
EVENT_STATUSES = ("borrador", "publicado", "agotado", "finalizado", "cancelado")
PUBLIC_CATALOG_STATUSES = ("publicado", "agotado")
TERMINAL_EVENT_STATUSES = ("finalizado", "cancelado")


class Event(Base):
    """Event entity stored in events_db.events."""

    __tablename__ = "events"
    __table_args__ = (
        Index("ix_events_status", "status"),
        Index("ix_events_category", "category"),
        Index("ix_events_city", "city"),
        Index("ix_events_start_at", "start_at"),
        Index("ix_events_organizer_id", "organizer_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(30), nullable=False)
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    venue: Mapped[str] = mapped_column(String(160), nullable=False)
    address: Mapped[str] = mapped_column(String(250), nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    cover_image_url: Mapped[str | None] = mapped_column(String(300), nullable=True)
    organizer_id: Mapped[int] = mapped_column(Integer, nullable=False)
    organizer_name: Mapped[str] = mapped_column(String(150), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="borrador")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_lima)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=now_lima, onupdate=now_lima
    )

    zones: Mapped[list["Zone"]] = relationship(
        "Zone",
        back_populates="event",
        cascade="all, delete-orphan",
        order_by="Zone.id",
    )

    @property
    def share_path(self) -> str:
        return f"/eventos/{self.id}"

    @property
    def total_capacity(self) -> int:
        return sum(z.total_capacity for z in self.zones)

    @property
    def sold_capacity(self) -> int:
        return sum(z.sold_capacity for z in self.zones)

    @property
    def reserved_capacity(self) -> int:
        return sum(z.reserved_capacity for z in self.zones)

    @property
    def available_capacity(self) -> int:
        return sum(z.available_capacity for z in self.zones)

    @property
    def min_price(self) -> Decimal | None:
        if not self.zones:
            return None
        return min(Decimal(str(z.price)) for z in self.zones)


class Zone(Base):
    """Ticket zone / locality entity stored in events_db.zones."""

    __tablename__ = "zones"
    __table_args__ = (
        UniqueConstraint("event_id", "name", name="uq_zones_event_name"),
        CheckConstraint("price >= 0", name="ck_zones_price_non_negative"),
        CheckConstraint("total_capacity >= 1", name="ck_zones_total_capacity_positive"),
        CheckConstraint("sold_capacity >= 0", name="ck_zones_sold_capacity_non_negative"),
        CheckConstraint("reserved_capacity >= 0", name="ck_zones_reserved_capacity_non_negative"),
        CheckConstraint("max_per_order >= 1", name="ck_zones_max_per_order_positive"),
        Index("ix_zones_event_id", "event_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("events.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    total_capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    sold_capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reserved_capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_per_order: Mapped[int] = mapped_column(Integer, nullable=False, default=6)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_lima)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=now_lima, onupdate=now_lima
    )

    event: Mapped["Event"] = relationship("Event", back_populates="zones")

    @property
    def available_capacity(self) -> int:
        return max(0, self.total_capacity - self.sold_capacity - self.reserved_capacity)

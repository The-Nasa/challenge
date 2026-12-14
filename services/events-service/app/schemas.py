"""Pydantic v2 request and response schemas aligned with openapi.yaml."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer, field_validator, model_validator

from app.utils.time_utils import to_lima_tz

TWO_PLACES = Decimal("0.01")


def _quantize_money(value: Decimal | int | float | str) -> Decimal:
    dec = Decimal(str(value))
    return dec.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


MoneyDecimal = Annotated[
    Decimal,
    PlainSerializer(lambda v: float(v.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)), return_type=float),
]

EventCategory = Literal["concierto", "conferencia", "teatro", "deporte", "feria"]
EventStatus = Literal["borrador", "publicado", "agotado", "finalizado", "cancelado"]
CreatableEventStatus = Literal["borrador", "publicado"]
ManualTargetStatus = Literal["borrador", "publicado", "finalizado", "cancelado"]
ReleaseSource = Literal["reservation_expired", "reservation_cancelled", "refund"]


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    timezone: str
    server_time: str


class ReadyResponse(BaseModel):
    status: str
    service: str
    database: str


class MessageResponse(BaseModel):
    message: str


class ZoneCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=2, max_length=80)
    price: MoneyDecimal = Field(..., ge=Decimal("0.00"))
    total_capacity: int = Field(..., ge=1)
    max_per_order: int = Field(default=6, ge=1)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("El nombre de la zona debe tener al menos 2 caracteres")
        return cleaned

    @field_validator("price", mode="before")
    @classmethod
    def quantize_price(cls, v: Decimal | int | float | str) -> Decimal:
        return _quantize_money(v)

    @model_validator(mode="after")
    def validate_limits(self) -> "ZoneCreate":
        if self.max_per_order > self.total_capacity:
            raise ValueError("max_per_order no puede ser mayor que total_capacity")
        return self


class ZoneUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=80)
    price: MoneyDecimal | None = Field(default=None, ge=Decimal("0.00"))
    total_capacity: int | None = Field(default=None, ge=1)
    max_per_order: int | None = Field(default=None, ge=1)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("El nombre de la zona debe tener al menos 2 caracteres")
        return cleaned

    @field_validator("price", mode="before")
    @classmethod
    def quantize_price(cls, v: Decimal | int | float | str | None) -> Decimal | None:
        if v is None:
            return None
        return _quantize_money(v)


class ZoneOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_id: int
    name: str
    price: MoneyDecimal
    total_capacity: int
    sold_capacity: int
    reserved_capacity: int
    available_capacity: int
    max_per_order: int

    @field_validator("price", mode="before")
    @classmethod
    def ensure_decimal(cls, v: Decimal | int | float | str) -> Decimal:
        return _quantize_money(v)


class EventCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=3, max_length=180)
    description: str = Field(..., min_length=5)
    category: EventCategory
    start_at: datetime
    end_at: datetime
    venue: str = Field(..., min_length=2, max_length=160)
    address: str = Field(..., min_length=2, max_length=250)
    city: str = Field(..., min_length=2, max_length=100)
    cover_image_url: str | None = Field(default=None, max_length=300)
    organizer_id: int | None = Field(default=None, ge=1)
    status: CreatableEventStatus = "borrador"
    zones: list[ZoneCreate] = Field(default_factory=list)

    @field_validator("title", "description", "venue", "address", "city")
    @classmethod
    def strip_text(cls, v: str) -> str:
        return v.strip()

    @model_validator(mode="after")
    def validate_dates(self) -> "EventCreate":
        start = to_lima_tz(self.start_at)
        end = to_lima_tz(self.end_at)
        if end <= start:
            raise ValueError("La fecha de fin (end_at) debe ser posterior a la fecha de inicio (start_at)")
        self.start_at = start
        self.end_at = end
        return self


class EventUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=3, max_length=180)
    description: str | None = Field(default=None, min_length=5)
    category: EventCategory | None = None
    start_at: datetime | None = None
    end_at: datetime | None = None
    venue: str | None = Field(default=None, min_length=2, max_length=160)
    address: str | None = Field(default=None, min_length=2, max_length=250)
    city: str | None = Field(default=None, min_length=2, max_length=100)
    cover_image_url: str | None = Field(default=None, max_length=300)

    @field_validator("title", "description", "venue", "address", "city")
    @classmethod
    def strip_optional_text(cls, v: str | None) -> str | None:
        if v is None:
            return None
        return v.strip()


class EventStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: ManualTargetStatus


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    category: EventCategory
    start_at: datetime
    end_at: datetime
    venue: str
    address: str
    city: str
    cover_image_url: str | None = None
    organizer_id: int
    organizer_name: str
    status: EventStatus
    share_path: str
    min_price: MoneyDecimal | None = None
    total_capacity: int
    sold_capacity: int
    reserved_capacity: int
    available_capacity: int
    zones: list[ZoneOut]
    created_at: datetime

    @field_validator("min_price", mode="before")
    @classmethod
    def ensure_min_price_decimal(cls, v: Decimal | int | float | str | None) -> Decimal | None:
        if v is None:
            return None
        return _quantize_money(v)


class CapacityActionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    quantity: int = Field(..., ge=1)
    order_id: int | None = None
    source: ReleaseSource | None = None


class CapacityActionResponse(BaseModel):
    zone_id: int
    event_id: int
    zone_name: str | None = None
    unit_price: MoneyDecimal | None = None
    released: bool
    available_capacity: int
    event_status: str
    reason: str | None = None

    @field_validator("unit_price", mode="before")
    @classmethod
    def ensure_unit_price_decimal(cls, v: Decimal | int | float | str | None) -> Decimal | None:
        if v is None:
            return None
        return _quantize_money(v)


class InternalZoneSnapshotOut(BaseModel):
    """Snapshot returned to tickets-service when inspecting a zone before checkout."""

    id: int
    zone_id: int
    event_id: int
    name: str
    zone_name: str
    price: MoneyDecimal
    unit_price: MoneyDecimal
    total_capacity: int
    sold_capacity: int
    reserved_capacity: int
    available_capacity: int
    max_per_order: int
    event_title: str
    event_start_at: datetime
    event_end_at: datetime
    venue: str
    address: str
    city: str
    category: EventCategory
    organizer_id: int
    organizer_name: str
    event_status: EventStatus


class InternalEventsSummaryOut(BaseModel):
    """Aggregated capacity and event metrics for executive dashboard KPIs."""

    total_events: int
    active_events_count: int
    published_events_count: int
    sold_out_events_count: int
    finished_events_count: int
    cancelled_events_count: int
    draft_events_count: int
    total_capacity: int
    sold_capacity: int
    reserved_capacity: int
    available_capacity: int
    average_occupancy_pct: float

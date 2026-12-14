"""Pydantic v2 request and response schemas aligned with openapi.yaml."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.utils.time_utils import quantize_money, to_lima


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


class OrderCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: int = Field(..., ge=1)
    zone_id: int = Field(..., ge=1)
    quantity: int = Field(..., ge=1)
    attendee_name: str | None = Field(default=None, max_length=150)
    attendee_dni: str | None = Field(default=None, pattern=r"^\d{8}$")
    coupon_code: str | None = Field(default=None, max_length=40)

    @field_validator("attendee_name", "coupon_code", mode="before")
    @classmethod
    def _strip_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned if cleaned else None

    @field_validator("attendee_dni", mode="before")
    @classmethod
    def _clean_dni(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned if cleaned else None


class TicketOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: int
    buyer_user_id: int
    event_id: int
    event_title: str
    event_start_at: datetime
    venue: str
    zone_id: int
    zone_name: str
    attendee_name: str
    attendee_dni: str | None = None
    unit_price: Decimal
    ticket_code: str
    qr_payload: str
    status: Literal["emitido", "usado", "reembolsado", "cancelado"]
    checked_in_at: datetime | None = None
    checked_in_by_name: str | None = None
    created_at: datetime

    @field_validator("event_start_at", "created_at", mode="after")
    @classmethod
    def _ensure_lima_required(cls, value: datetime) -> datetime:
        return to_lima(value)

    @field_validator("checked_in_at", mode="after")
    @classmethod
    def _ensure_lima_optional(cls, value: datetime | None) -> datetime | None:
        return to_lima(value) if value is not None else None

    @field_validator("unit_price", mode="after")
    @classmethod
    def _quantize_unit_price(cls, value: Decimal) -> Decimal:
        return quantize_money(value)


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_code: str
    buyer_user_id: int
    buyer_name: str
    buyer_email: str
    attendee_name: str
    attendee_dni: str | None = None
    event_id: int
    organizer_id: int
    event_title: str
    event_start_at: datetime
    venue: str
    city: str
    zone_id: int
    zone_name: str
    quantity: int
    unit_price: Decimal
    subtotal_amount: Decimal
    coupon_code: str | None = None
    discount_amount: Decimal
    total_amount: Decimal
    status: Literal["pendiente_pago", "pagada", "expirada", "cancelada", "reembolsada"]
    payment_id: int | None = None
    expires_at: datetime
    paid_at: datetime | None = None
    created_at: datetime
    tickets: list[TicketOut] = Field(default_factory=list)

    @field_validator("event_start_at", "expires_at", "created_at", mode="after")
    @classmethod
    def _ensure_lima_required(cls, value: datetime) -> datetime:
        return to_lima(value)

    @field_validator("paid_at", mode="after")
    @classmethod
    def _ensure_lima_optional(cls, value: datetime | None) -> datetime | None:
        return to_lima(value) if value is not None else None

    @field_validator("unit_price", "subtotal_amount", "discount_amount", "total_amount", mode="after")
    @classmethod
    def _quantize_money_fields(cls, value: Decimal) -> Decimal:
        return quantize_money(value)


class ExpireStaleResponse(BaseModel):
    expired_orders_count: int
    released_seats_count: int
    expired_order_ids: list[int]


class CheckInRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    qr_code: str = Field(..., min_length=3, max_length=128)
    event_id: int | None = Field(default=None, ge=1)

    @field_validator("qr_code", mode="before")
    @classmethod
    def _normalize_qr(cls, value: str) -> str:
        return value.strip().upper() if isinstance(value, str) else value


class CheckInResponse(BaseModel):
    valid: bool
    decision: Literal["VALIDO", "RECHAZADO"]
    reason_code: Literal[
        "INGRESO_REGISTRADO",
        "YA_USADO",
        "REEMBOLSADO",
        "CANCELADO",
        "INVALIDO",
        "OTRO_EVENTO",
    ]
    message: str
    first_checked_in_at: str | None = None
    checked_in_by_name: str | None = None
    ticket: TicketOut | None = None


class ZoneAttendanceOut(BaseModel):
    zone_id: int
    zone_name: str
    sold: int
    checked_in: int
    pending: int
    occupancy_pct: float


class RecentCheckInOut(BaseModel):
    ticket_code: str
    attendee_name: str
    zone_name: str
    checked_in_at: str
    validator_name: str | None = None


class EventAttendanceResponse(BaseModel):
    event_id: int
    event_title: str | None = None
    sold_tickets: int
    checked_in_tickets: int
    pending_checkin_tickets: int
    attendance_pct: float
    by_zone: list[ZoneAttendanceOut]
    recent_checkins: list[RecentCheckInOut]


class ConfirmPaymentInternalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    payment_id: int = Field(..., ge=1)
    paid_amount: Decimal = Field(..., ge=Decimal("0.00"))
    coupon_code: str | None = Field(default=None, max_length=40)
    discount_amount: Decimal | None = Field(default=None, ge=Decimal("0.00"))


class RefundOrderInternalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(..., min_length=1, max_length=500)
    refunded_by_user_id: int = Field(..., ge=1)


class RefundOrderInternalResponse(BaseModel):
    order_id: int
    status: Literal["reembolsada"]
    invalidated_tickets_count: int
    capacity_released: bool
    release_reason: str | None = None


class AttendanceReportRow(BaseModel):
    ticket_id: int
    ticket_code: str
    order_id: int
    event_id: int
    event_title: str
    event_start_at: datetime
    organizer_id: int
    zone_id: int
    zone_name: str
    attendee_name: str
    attendee_dni: str | None = None
    buyer_user_id: int
    unit_price: Decimal
    status: str
    checked_in: bool
    checked_in_at: datetime | None = None
    checked_in_at_formatted: str | None = None
    checked_in_by_name: str | None = None
    created_at: datetime

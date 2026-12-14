"""Strict Pydantic v2 schemas aligned 100% with openapi.yaml."""
from __future__ import annotations

import re
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

RUC_PATTERN = re.compile(r"^\d{11}$")
COUPON_CODE_PATTERN = re.compile(r"^[A-Z0-9_-]{3,40}$")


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


class PaymentCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_id: int = Field(..., ge=1)
    payment_method: Literal["yape", "plin", "tarjeta", "transferencia"]
    operation_number: str = Field(..., min_length=3, max_length=80)
    amount: Decimal = Field(..., ge=Decimal("0.00"))
    coupon_code: Optional[str] = None

    @field_validator("operation_number")
    @classmethod
    def clean_operation_number(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("El número de operación debe tener al menos 3 caracteres")
        return cleaned

    @field_validator("coupon_code")
    @classmethod
    def normalize_optional_coupon(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip().upper()
        return cleaned or None


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    receipt_number: str
    order_id: int
    order_code: str
    buyer_user_id: int
    buyer_name: str
    buyer_email: str
    event_id: int
    organizer_id: int
    event_title: str
    zone_name: str
    quantity: int
    subtotal_amount: float
    coupon_code: Optional[str] = None
    discount_amount: float
    amount: float
    payment_method: Literal["yape", "plin", "tarjeta", "transferencia"]
    operation_number: str
    voucher_url: Optional[str] = None
    status: Literal["confirmado", "reembolsado"]
    paid_at: datetime


class PaymentConfirmResponse(BaseModel):
    payment: PaymentOut
    tickets: list[dict[str, Any]] = Field(default_factory=list)


class RefundRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(..., min_length=5, max_length=500)

    @field_validator("reason")
    @classmethod
    def validate_non_blank_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 5:
            raise ValueError("El motivo del reembolso es obligatorio (mínimo 5 caracteres)")
        return cleaned


class RefundOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    payment_id: int
    order_id: int
    amount: float
    reason: str
    refunded_by_user_id: int
    refunded_by_name: str
    capacity_released: bool
    refunded_at: datetime


class RefundExecutionResponse(BaseModel):
    payment: PaymentOut
    refund: RefundOut
    invalidated_tickets_count: int
    capacity_released: bool
    message: str


class CouponCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(..., min_length=3, max_length=40)
    discount_type: Literal["percentage", "fixed"]
    discount_value: Decimal = Field(..., gt=Decimal("0"))
    valid_from: datetime
    valid_until: datetime
    max_uses: int = Field(..., ge=1)
    event_id: Optional[int] = Field(default=None, ge=1)
    is_active: bool = True

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if not COUPON_CODE_PATTERN.match(cleaned):
            raise ValueError(
                "El código del cupón debe tener 3 a 40 caracteres alfanuméricos sin espacios (A-Z, 0-9, -, _)"
            )
        return cleaned

    @model_validator(mode="after")
    def validate_business_bounds(self) -> "CouponCreateRequest":
        if self.valid_until <= self.valid_from:
            raise ValueError("La fecha de fin de vigencia debe ser posterior a la fecha de inicio")
        if self.discount_type == "percentage" and (
            self.discount_value < Decimal("1") or self.discount_value > Decimal("100")
        ):
            raise ValueError("El descuento porcentual debe estar entre 1 y 100")
        return self


class CouponUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    discount_value: Optional[Decimal] = Field(default=None, gt=Decimal("0"))
    valid_until: Optional[datetime] = None
    max_uses: Optional[int] = Field(default=None, ge=1)
    is_active: Optional[bool] = None


class CouponValidateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(..., min_length=1, max_length=40)
    event_id: Optional[int] = Field(default=None, ge=1)
    subtotal: Decimal = Field(..., ge=Decimal("0.00"))


class CouponValidationResponse(BaseModel):
    valid: bool
    code: str
    discount_type: Optional[Literal["percentage", "fixed"]] = None
    discount_value: Optional[float] = None
    subtotal: float
    discount_amount: float
    final_amount: float
    message: str


class CouponOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    discount_type: Literal["percentage", "fixed"]
    discount_value: float
    valid_from: datetime
    valid_until: datetime
    max_uses: int
    current_uses: int
    event_id: Optional[int] = None
    is_active: bool


class DashboardKPIsResponse(BaseModel):
    currency: str = "S/"
    timezone: str = "America/Lima"
    net_revenue_total: float
    net_revenue_month: float
    tickets_sold: int
    confirmed_payments_count: int
    refunds_total_amount: float
    refunds_count: int
    active_events_count: int
    average_occupancy_pct: float


class MonthlyChartPoint(BaseModel):
    year_month: str
    month_label: str
    net_revenue: float
    tickets_sold: int


class EventChartPoint(BaseModel):
    event_id: int
    event_title: str
    net_revenue: float
    tickets_sold: int
    payments_count: int


class PaymentMethodChartPoint(BaseModel):
    payment_method: str
    net_revenue: float
    tickets_sold: int
    payments_count: int


class DashboardChartsResponse(BaseModel):
    currency: str = "S/"
    timezone: str = "America/Lima"
    monthly_last_6_months: list[MonthlyChartPoint]
    by_event: list[EventChartPoint]
    by_payment_method: list[PaymentMethodChartPoint]


class ReportPreviewResponse(BaseModel):
    report_type: Literal["sales", "attendance", "refunds"]
    currency: str = "S/"
    timezone: str = "America/Lima"
    generated_at: str
    filters: dict[str, Any]
    summary: dict[str, Any]
    rows: list[dict[str, Any]]


class PlatformSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    business_name: str = Field(..., min_length=2, max_length=160)
    ruc: Optional[str] = None
    phone: Optional[str] = Field(default=None, max_length=30)
    address: Optional[str] = Field(default=None, max_length=250)
    support_email: Optional[EmailStr] = None

    @field_validator("business_name")
    @classmethod
    def clean_business_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("El nombre comercial debe tener al menos 2 caracteres")
        return cleaned

    @field_validator("ruc", mode="before")
    @classmethod
    def validate_optional_ruc(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = str(value).strip()
        if not cleaned:
            return None
        if not RUC_PATTERN.match(cleaned):
            raise ValueError("El RUC debe contener exactamente 11 dígitos numéricos")
        return cleaned

    @field_validator("support_email", mode="before")
    @classmethod
    def empty_email_to_none(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = str(value).strip()
        return cleaned or None


class PlatformSettingsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    business_name: str
    ruc: Optional[str] = None
    logo_url: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    support_email: Optional[str] = None

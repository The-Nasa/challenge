from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal, Optional

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator

from app.utils.time_utils import to_decimal

DNI_RE = re.compile(r"^\d{8}$")
PHONE_RE = re.compile(r"^\d{9}$")
RUC_RE = re.compile(r"^\d{11}$")
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


def _validate_email_str(v: str) -> str:
    val = v.strip().lower()
    if len(val) > 180 or not EMAIL_RE.match(val):
        raise ValueError("Ingrese un correo electrónico válido")
    return val


ValidEmailStr = Annotated[str, AfterValidator(_validate_email_str)]


# ---------------------------------------------------------------------------
# Módulo 1: Autenticación y Usuarios
# ---------------------------------------------------------------------------

class LoginRequest(BaseModel):
    email: ValidEmailStr
    password: str = Field(min_length=1)


class ForgotPasswordRequest(BaseModel):
    email: ValidEmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=10)
    new_password: str = Field(min_length=8, max_length=128)


class UserCreateRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: ValidEmailStr
    password: str = Field(min_length=8, max_length=128)
    role: Literal["admin", "operador"] = "operador"

    @field_validator("full_name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        val = v.strip()
        if len(val) < 2:
            raise ValueError("El nombre completo debe tener al menos 2 caracteres")
        return val


class UserUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    email: Optional[ValidEmailStr] = None
    password: Optional[str] = Field(default=None, min_length=8, max_length=128)
    role: Optional[Literal["admin", "operador"]] = None
    is_active: Optional[bool] = None
    unlock: Optional[bool] = None


class StatusToggleRequest(BaseModel):
    is_active: bool


# ---------------------------------------------------------------------------
# Módulo 2: Clientes
# ---------------------------------------------------------------------------

class ClientCreateRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    dni: str
    phone: str
    address: str = Field(min_length=3, max_length=255)
    reference: str = Field(default="", max_length=255)
    zone: str = Field(default="General", max_length=80)
    route_order: int = Field(default=0, ge=0)
    email: Optional[ValidEmailStr] = None
    notes: str = Field(default="", max_length=2000)

    @field_validator("email", mode="before")
    @classmethod
    def empty_email_to_none(cls, v):
        if isinstance(v, str) and not v.strip():
            return None
        return v

    @field_validator("dni")
    @classmethod
    def validate_dni(cls, v: str) -> str:
        val = v.strip()
        if not DNI_RE.match(val):
            raise ValueError("El DNI debe tener exactamente 8 dígitos numéricos")
        return val

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        val = v.strip()
        if not PHONE_RE.match(val):
            raise ValueError("El celular debe tener exactamente 9 dígitos numéricos")
        return val

    @field_validator("full_name", "address", "reference", "zone", "notes")
    @classmethod
    def strip_strings(cls, v: str) -> str:
        return v.strip()


class ClientUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    dni: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = Field(default=None, min_length=3, max_length=255)
    reference: Optional[str] = Field(default=None, max_length=255)
    zone: Optional[str] = Field(default=None, max_length=80)
    route_order: Optional[int] = Field(default=None, ge=0)
    email: Optional[ValidEmailStr] = None
    notes: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("email", mode="before")
    @classmethod
    def empty_email_to_none(cls, v):
        if isinstance(v, str) and not v.strip():
            return None
        return v

    @field_validator("dni")
    @classmethod
    def validate_dni(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        val = v.strip()
        if not DNI_RE.match(val):
            raise ValueError("El DNI debe tener exactamente 8 dígitos numéricos")
        return val

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        val = v.strip()
        if not PHONE_RE.match(val):
            raise ValueError("El celular debe tener exactamente 9 dígitos numéricos")
        return val


# ---------------------------------------------------------------------------
# Módulo 3: Planes de Pensión
# ---------------------------------------------------------------------------

class PlanCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=1000)
    price: Decimal
    duration_type: Literal["semanal", "quincenal", "mensual"]
    service_days: Literal["lunes_a_viernes", "lunes_a_sabado"]
    included_meals: str = Field(min_length=2, max_length=150)

    @field_validator("price", mode="before")
    @classmethod
    def validate_price(cls, v) -> Decimal:
        dec = to_decimal(v)
        if dec <= Decimal("0.00"):
            raise ValueError("El precio del plan debe ser mayor a 0")
        return dec

    @field_validator("name", "description", "included_meals")
    @classmethod
    def strip_text(cls, v: str) -> str:
        return v.strip()


class PlanUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    description: Optional[str] = Field(default=None, max_length=1000)
    price: Optional[Decimal] = None
    duration_type: Optional[Literal["semanal", "quincenal", "mensual"]] = None
    service_days: Optional[Literal["lunes_a_viernes", "lunes_a_sabado"]] = None
    included_meals: Optional[str] = Field(default=None, min_length=2, max_length=150)

    @field_validator("price", mode="before")
    @classmethod
    def validate_price(cls, v) -> Optional[Decimal]:
        if v is None:
            return None
        dec = to_decimal(v)
        if dec <= Decimal("0.00"):
            raise ValueError("El precio del plan debe ser mayor a 0")
        return dec


# ---------------------------------------------------------------------------
# Módulo 4: Suscripciones
# ---------------------------------------------------------------------------

class SubscriptionCreateRequest(BaseModel):
    client_id: int
    plan_id: int
    start_date: date
    apply_credit: bool = True
    notes: str = Field(default="", max_length=1000)


class SubscriptionSuspendRequest(BaseModel):
    start_date: date
    end_date: date
    reason: str = Field(min_length=3, max_length=255)

    @field_validator("reason")
    @classmethod
    def strip_reason(cls, v: str) -> str:
        val = v.strip()
        if len(val) < 3:
            raise ValueError("El motivo de suspensión debe tener al menos 3 caracteres")
        return val


class SubscriptionRenewRequest(BaseModel):
    start_date: Optional[date] = None
    apply_credit: bool = True


class SubscriptionChangePlanRequest(BaseModel):
    new_plan_id: int


class SubscriptionCancelRequest(BaseModel):
    reason: str = Field(default="Cancelación solicitada", max_length=255)


# ---------------------------------------------------------------------------
# Módulo 5: Pagos
# ---------------------------------------------------------------------------

class PaymentCreateRequest(BaseModel):
    client_id: int
    subscription_id: Optional[int] = None
    amount: Decimal
    payment_date: Optional[date] = None
    method: Literal["efectivo", "yape", "plin", "transferencia"]
    operation_number: str = Field(default="", max_length=80)
    notes: str = Field(default="", max_length=1000)

    @field_validator("amount", mode="before")
    @classmethod
    def validate_amount(cls, v) -> Decimal:
        dec = to_decimal(v)
        if dec <= Decimal("0.00"):
            raise ValueError("El monto del pago debe ser mayor a 0")
        return dec


class PaymentVoidRequest(BaseModel):
    void_reason: str = Field(min_length=3, max_length=255)

    @field_validator("void_reason")
    @classmethod
    def strip_reason(cls, v: str) -> str:
        val = v.strip()
        if len(val) < 3:
            raise ValueError("El motivo de anulación es obligatorio (mínimo 3 caracteres)")
        return val


# ---------------------------------------------------------------------------
# Módulo 6: Menú del Día
# ---------------------------------------------------------------------------

class DailyMenuUpsertRequest(BaseModel):
    entrada: str = Field(min_length=1, max_length=200)
    plato_fondo: str = Field(min_length=1, max_length=200)
    bebida: str = Field(min_length=1, max_length=150)
    postre: str = Field(min_length=1, max_length=150)
    notes: str = Field(default="", max_length=1000)

    @field_validator("entrada", "plato_fondo", "bebida", "postre", "notes")
    @classmethod
    def strip_menu_fields(cls, v: str) -> str:
        return v.strip()


class CopyWeekMenuRequest(BaseModel):
    source_week_start: date
    target_week_start: date
    overwrite: bool = True


# ---------------------------------------------------------------------------
# Módulo 7: Entregas
# ---------------------------------------------------------------------------

class DeliveryUpdateRequest(BaseModel):
    status: Literal["entregada", "no_entregada", "reprogramada"]
    delivered_at: Optional[datetime] = None
    failure_reason: Optional[str] = Field(default=None, max_length=255)
    non_delivery_policy: Optional[Literal["reponer", "descontar"]] = None
    rescheduled_to_date: Optional[date] = None
    notes: Optional[str] = Field(default=None, max_length=1000)


class DeliveryReorderItem(BaseModel):
    delivery_id: int
    zone: str = Field(min_length=1, max_length=80)
    route_order: int = Field(ge=0)


class DeliveryReorderRequest(BaseModel):
    items: list[DeliveryReorderItem] = Field(min_length=1)


# ---------------------------------------------------------------------------
# Módulo 10: Configuración del Negocio
# ---------------------------------------------------------------------------

class BusinessSettingsUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    business_name: str = Field(min_length=2, max_length=150)
    ruc: Optional[str] = None
    phone: str = Field(default="", max_length=20)
    address: str = Field(default="", max_length=255)
    default_non_delivery_policy: Literal["reponer", "descontar"] = "reponer"

    @field_validator("ruc", mode="before")
    @classmethod
    def validate_ruc(cls, v):
        if v is None:
            return None
        val = str(v).strip()
        if not val:
            return None
        if not RUC_RE.match(val):
            raise ValueError("El RUC debe tener exactamente 11 dígitos numéricos")
        return val

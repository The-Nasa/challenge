"""Pydantic v2 request and response schemas aligned with OpenAPI 3.1 contract."""
from __future__ import annotations

import re
from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.config import DNI_LENGTH, MAX_PASSWORD_BYTES, MIN_PASSWORD_LENGTH, PHONE_LENGTH

DNI_REGEX = re.compile(rf"^\d{{{DNI_LENGTH}}}$")
PHONE_REGEX = re.compile(rf"^\d{{{PHONE_LENGTH}}}$")
HAS_LETTER_REGEX = re.compile(r"[A-Za-z]")
HAS_DIGIT_REGEX = re.compile(r"\d")


class UserRole(str, Enum):
    """Supported TicketWave RBAC roles (RF-04)."""

    ADMIN = "admin"
    ORGANIZADOR = "organizador"
    VALIDADOR = "validador"
    COMPRADOR = "comprador"


def _validate_full_name(value: str) -> str:
    cleaned = value.strip()
    if len(cleaned) < 3 or len(cleaned) > 150:
        raise ValueError("El nombre completo debe tener entre 3 y 150 caracteres")
    return cleaned


def _validate_dni(value: str) -> str:
    cleaned = value.strip()
    if not DNI_REGEX.fullmatch(cleaned):
        raise ValueError(f"El DNI debe tener exactamente {DNI_LENGTH} dígitos numéricos")
    return cleaned


def _validate_phone(value: str) -> str:
    cleaned = value.strip()
    if not PHONE_REGEX.fullmatch(cleaned):
        raise ValueError(f"El celular debe tener exactamente {PHONE_LENGTH} dígitos numéricos")
    return cleaned


def _validate_email(value: EmailStr) -> str:
    return str(value).strip().lower()


def _validate_strong_password(value: str) -> str:
    if len(value) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"La contraseña debe tener al menos {MIN_PASSWORD_LENGTH} caracteres")
    if len(value.encode("utf-8")) > MAX_PASSWORD_BYTES:
        raise ValueError(f"La contraseña no puede superar {MAX_PASSWORD_BYTES} bytes")
    if not HAS_LETTER_REGEX.search(value) or not HAS_DIGIT_REGEX.search(value):
        raise ValueError("La contraseña debe incluir al menos una letra y un número")
    return value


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
    detail: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    dni: str
    phone: str
    email: EmailStr
    role: UserRole
    is_active: bool
    failed_login_attempts: int
    locked_until: datetime | None = None
    created_at: datetime


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=3, max_length=150)
    dni: str = Field(pattern=r"^\d{8}$")
    phone: str = Field(pattern=r"^\d{9}$")
    email: EmailStr
    password: str = Field(min_length=MIN_PASSWORD_LENGTH)

    @field_validator("full_name")
    @classmethod
    def check_full_name(cls, v: str) -> str:
        return _validate_full_name(v)

    @field_validator("dni")
    @classmethod
    def check_dni(cls, v: str) -> str:
        return _validate_dni(v)

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        return _validate_phone(v)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: EmailStr) -> str:
        return _validate_email(v)

    @field_validator("password")
    @classmethod
    def check_password(cls, v: str) -> str:
        return _validate_strong_password(v)


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=1)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: EmailStr) -> str:
        return _validate_email(v)


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: UserOut


class ForgotPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: EmailStr) -> str:
        return _validate_email(v)


class ForgotPasswordResponse(BaseModel):
    detail: str
    reset_token: str | None = None
    expires_in_minutes: int | None = None


class ResetPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=1)
    new_password: str = Field(min_length=MIN_PASSWORD_LENGTH)

    @field_validator("new_password")
    @classmethod
    def check_new_password(cls, v: str) -> str:
        return _validate_strong_password(v)


class AdminCreateUserRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=3, max_length=150)
    dni: str = Field(pattern=r"^\d{8}$")
    phone: str = Field(pattern=r"^\d{9}$")
    email: EmailStr
    password: str = Field(min_length=MIN_PASSWORD_LENGTH)
    role: UserRole
    is_active: bool = True

    @field_validator("full_name")
    @classmethod
    def check_full_name(cls, v: str) -> str:
        return _validate_full_name(v)

    @field_validator("dni")
    @classmethod
    def check_dni(cls, v: str) -> str:
        return _validate_dni(v)

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        return _validate_phone(v)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: EmailStr) -> str:
        return _validate_email(v)

    @field_validator("password")
    @classmethod
    def check_password(cls, v: str) -> str:
        return _validate_strong_password(v)


class AdminUpdateUserRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(default=None, min_length=3, max_length=150)
    dni: str | None = Field(default=None, pattern=r"^\d{8}$")
    phone: str | None = Field(default=None, pattern=r"^\d{9}$")
    email: EmailStr | None = None
    role: UserRole | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=MIN_PASSWORD_LENGTH)

    @field_validator("full_name")
    @classmethod
    def check_full_name(cls, v: str | None) -> str | None:
        return _validate_full_name(v) if v is not None else None

    @field_validator("dni")
    @classmethod
    def check_dni(cls, v: str | None) -> str | None:
        return _validate_dni(v) if v is not None else None

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str | None) -> str | None:
        return _validate_phone(v) if v is not None else None

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: EmailStr | None) -> str | None:
        return _validate_email(v) if v is not None else None

    @field_validator("password")
    @classmethod
    def check_password(cls, v: str | None) -> str | None:
        return _validate_strong_password(v) if v is not None else None


class AuditLogCreateInternal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actor_user_id: int | None = None
    actor_email: str | None = None
    actor_role: str | None = None
    service_name: str = Field(min_length=1, max_length=50)
    action: str = Field(min_length=1, max_length=80)
    entity_type: str = Field(min_length=1, max_length=50)
    entity_id: str | None = Field(default=None, max_length=64)
    details: str | None = None
    ip_address: str | None = Field(default=None, max_length=64)


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor_user_id: int | None = None
    actor_email: str | None = None
    actor_role: str | None = None
    service_name: str
    action: str
    entity_type: str
    entity_id: str | None = None
    details: str | None = None
    ip_address: str | None = None
    created_at: datetime


class SessionValidateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    jti: str = Field(min_length=1, max_length=64)


class SessionValidateResponse(BaseModel):
    valid: bool
    user_id: int | None = None
    role: str | None = None
    full_name: str | None = None
    email: str | None = None
    reason: str | None = None

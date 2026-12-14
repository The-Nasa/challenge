"""Typing Protocols and DTOs for sibling microservice HTTP clients (DIP)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Protocol

from app.utils.pdf_qr import ProducerBranding


@dataclass(frozen=True)
class SessionValidationResult:
    valid: bool
    user_id: int | None = None
    role: str | None = None
    full_name: str | None = None
    email: str | None = None
    reason: str | None = None


@dataclass(frozen=True)
class ZoneSnapshot:
    zone_id: int
    event_id: int
    zone_name: str
    unit_price: Decimal
    total_capacity: int
    sold_capacity: int
    reserved_capacity: int
    available_capacity: int
    max_per_order: int
    event_title: str
    event_status: str
    event_start_at: datetime
    venue: str
    city: str
    organizer_id: int


@dataclass(frozen=True)
class CapacityActionResult:
    zone_id: int
    event_id: int
    released: bool
    available_capacity: int
    event_status: str
    reason: str | None = None


@dataclass(frozen=True)
class CouponPreviewResult:
    valid: bool
    discount_amount: Decimal
    final_amount: Decimal
    message: str | None = None


class AuthClientProtocol(Protocol):
    """Contract for identity session validation and cross-service audit logging."""

    def validate_session(self, jti: str) -> SessionValidationResult:
        ...

    def record_audit_log(
        self,
        *,
        action: str,
        entity_type: str,
        entity_id: str | None = None,
        actor_user_id: int | None = None,
        actor_email: str | None = None,
        actor_role: str | None = None,
        details: str | None = None,
        ip_address: str | None = None,
    ) -> None:
        ...


class EventsClientProtocol(Protocol):
    """Contract for event/zone snapshots and atomic capacity orchestration."""

    def get_zone_snapshot(self, zone_id: int) -> ZoneSnapshot:
        ...

    def reserve_capacity(self, zone_id: int, quantity: int, order_id: int | None = None) -> CapacityActionResult:
        ...

    def confirm_sale(self, zone_id: int, quantity: int, order_id: int) -> CapacityActionResult:
        ...

    def release_capacity(
        self,
        zone_id: int,
        quantity: int,
        order_id: int | None,
        source: str,
    ) -> CapacityActionResult:
        ...


class PaymentsClientProtocol(Protocol):
    """Contract for coupon preview and producer commercial branding lookup."""

    def preview_coupon(
        self,
        code: str,
        subtotal: Decimal,
        event_id: int | None = None,
    ) -> CouponPreviewResult:
        ...

    def get_producer_branding(self) -> ProducerBranding:
        ...

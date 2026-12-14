"""Protocol interfaces for sibling microservice gateways (Dependency Inversion)."""
from __future__ import annotations

from datetime import date
from typing import Any, Optional, Protocol


class AuthGateway(Protocol):
    def validate_session(self, jti: str) -> dict[str, Any]:
        """Validate active non-revoked session via POST /api/auth/internal/sessions/validate."""
        ...

    def post_audit_log(
        self,
        *,
        actor_user_id: Optional[int],
        actor_email: Optional[str],
        actor_role: Optional[str],
        action: str,
        entity_type: str,
        entity_id: Optional[str],
        details: Optional[str] = None,
    ) -> None:
        """Emit cross-cutting audit event via POST /api/auth/internal/audit-logs."""
        ...


class TicketsGateway(Protocol):
    def get_order(self, order_id: int) -> dict[str, Any]:
        """Fetch order snapshot via GET /api/tickets/internal/orders/{order_id}."""
        ...

    def confirm_payment(
        self,
        order_id: int,
        *,
        payment_id: int,
        paid_amount: float,
        coupon_code: Optional[str],
        discount_amount: float,
    ) -> dict[str, Any]:
        """Confirm order payment & emit QR tickets via POST /api/tickets/internal/orders/{order_id}/confirm-payment."""
        ...

    def refund_order(
        self,
        order_id: int,
        *,
        reason: str,
        refunded_by_user_id: int,
    ) -> dict[str, Any]:
        """Refund order & invalidate QR tickets via POST /api/tickets/internal/orders/{order_id}/refund."""
        ...

    def get_attendance_report(
        self,
        *,
        event_id: Optional[int] = None,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        organizer_id: Optional[int] = None,
    ) -> list[dict[str, Any]]:
        """Fetch attendee check-in rows via GET /api/tickets/internal/attendance-report."""
        ...


class EventsGateway(Protocol):
    def get_summary(self, *, organizer_id: Optional[int] = None) -> dict[str, Any]:
        """Fetch active events & occupancy metrics via GET /api/events/internal/summary."""
        ...

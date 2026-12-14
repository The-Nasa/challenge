"""Pytest fixtures: isolated SQLite :memory: payments_db and injectable sibling HTTP mocks."""
from __future__ import annotations

import os
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

# Configure test environment before importing app modules
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["JWT_SECRET_KEY"] = "test-secret-payments-unit-0123456789"
os.environ["INTERNAL_SERVICE_TOKEN"] = "test-internal-token-payments"
os.environ["SESSION_VALIDATION_MODE"] = "remote"

from app.database import Base, build_engine, get_db, seed_platform_settings  # noqa: E402
from app.dependencies import (  # noqa: E402
    get_events_client,
    get_tickets_client,
    get_upload_dir,
)
from app.exceptions import ConflictError, NotFoundError  # noqa: E402
from app.main import app  # noqa: E402
from app.models import PlatformSettings  # noqa: E402
from app.security import get_auth_client  # noqa: E402
from app.utils.time_utils import now_lima  # noqa: E402

TEST_JWT_SECRET = os.environ["JWT_SECRET_KEY"]
TEST_INTERNAL_TOKEN = os.environ["INTERNAL_SERVICE_TOKEN"]


class FakeAuthGateway:
    """In-memory fake for auth-service session validation and audit ingestion."""

    def __init__(self) -> None:
        self.revoked_jtis: set[str] = set()
        self.audit_logs: list[dict[str, Any]] = []

    def validate_session(self, jti: str) -> dict[str, Any]:
        if jti in self.revoked_jtis:
            return {"valid": False, "reason": "session_revoked"}
        return {"valid": True}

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
        self.audit_logs.append(
            {
                "actor_user_id": actor_user_id,
                "actor_email": actor_email,
                "actor_role": actor_role,
                "action": action,
                "entity_type": entity_type,
                "entity_id": entity_id,
                "details": details,
            }
        )


class FakeTicketsGateway:
    """In-memory fake for tickets-service internal order/refund/attendance endpoints."""

    def __init__(self) -> None:
        self.orders: dict[int, dict[str, Any]] = {}
        self.confirm_calls: list[dict[str, Any]] = []
        self.refund_calls: list[dict[str, Any]] = []
        self.attendance_rows: list[dict[str, Any]] = []
        self.fail_confirm_with_409: bool = False
        self.refund_capacity_released: bool = True

    def seed_order(
        self,
        order_id: int = 101,
        *,
        order_code: str = "ORD-20261214-000101",
        buyer_user_id: int = 10,
        buyer_name: str = "Ana Pérez",
        buyer_email: str = "ana@ticketwave.pe",
        event_id: int = 1,
        organizer_id: int = 2,
        event_title: str = "Festival Rock Lima 2026",
        zone_name: str = "VIP",
        quantity: int = 2,
        subtotal_amount: float = 240.0,
        coupon_code: Optional[str] = None,
        status: str = "pendiente_pago",
        expires_in_minutes: int = 15,
    ) -> dict[str, Any]:
        expires_at = (now_lima() + timedelta(minutes=expires_in_minutes)).isoformat()
        order = {
            "id": order_id,
            "order_code": order_code,
            "buyer_user_id": buyer_user_id,
            "buyer_name": buyer_name,
            "buyer_email": buyer_email,
            "event_id": event_id,
            "organizer_id": organizer_id,
            "event_title": event_title,
            "zone_id": 11,
            "zone_name": zone_name,
            "quantity": quantity,
            "unit_price": round(subtotal_amount / max(quantity, 1), 2),
            "subtotal_amount": subtotal_amount,
            "coupon_code": coupon_code,
            "discount_amount": 0.0,
            "total_amount": subtotal_amount,
            "status": status,
            "expires_at": expires_at,
            "created_at": now_lima().isoformat(),
            "tickets": [],
        }
        self.orders[order_id] = order
        return order

    def get_order(self, order_id: int) -> dict[str, Any]:
        if order_id not in self.orders:
            raise NotFoundError("La orden indicada no existe")
        return dict(self.orders[order_id])

    def confirm_payment(
        self,
        order_id: int,
        *,
        payment_id: int,
        paid_amount: float,
        coupon_code: Optional[str],
        discount_amount: float,
    ) -> dict[str, Any]:
        self.confirm_calls.append(
            {
                "order_id": order_id,
                "payment_id": payment_id,
                "paid_amount": paid_amount,
                "coupon_code": coupon_code,
                "discount_amount": discount_amount,
            }
        )
        if self.fail_confirm_with_409:
            raise ConflictError("La reserva expiró durante el pago")
        order = self.orders[order_id]
        order["status"] = "pagada"
        order["payment_id"] = payment_id
        tickets = [
            {
                "id": order_id * 10 + i,
                "order_id": order_id,
                "event_id": order["event_id"],
                "event_title": order["event_title"],
                "zone_name": order["zone_name"],
                "attendee_name": order["buyer_name"],
                "ticket_code": f"TW-{order_id:04X}{i:04X}-ABCD",
                "qr_payload": f"TW-{order_id:04X}{i:04X}-ABCD",
                "status": "emitido",
            }
            for i in range(1, int(order["quantity"]) + 1)
        ]
        order["tickets"] = tickets
        return dict(order)

    def refund_order(
        self,
        order_id: int,
        *,
        reason: str,
        refunded_by_user_id: int,
    ) -> dict[str, Any]:
        self.refund_calls.append(
            {
                "order_id": order_id,
                "reason": reason,
                "refunded_by_user_id": refunded_by_user_id,
            }
        )
        order = self.orders.get(order_id, {"quantity": 1})
        if order_id in self.orders:
            self.orders[order_id]["status"] = "reembolsada"
        return {
            "order_id": order_id,
            "status": "reembolsada",
            "invalidated_tickets_count": int(order.get("quantity", 1)),
            "capacity_released": self.refund_capacity_released,
        }

    def get_attendance_report(
        self,
        *,
        event_id: Optional[int] = None,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        organizer_id: Optional[int] = None,
    ) -> list[dict[str, Any]]:
        rows = list(self.attendance_rows)
        if event_id is not None:
            rows = [r for r in rows if r.get("event_id") == event_id]
        if organizer_id is not None:
            rows = [r for r in rows if r.get("organizer_id") in (None, organizer_id)]
        return rows


class FakeEventsGateway:
    """In-memory fake for events-service internal KPI summary."""

    def __init__(self) -> None:
        self.summary_by_org: dict[Optional[int], dict[str, Any]] = {
            None: {"active_events_count": 4, "average_occupancy_pct": 72.5},
            2: {"active_events_count": 2, "average_occupancy_pct": 80.0},
            3: {"active_events_count": 1, "average_occupancy_pct": 50.0},
        }

    def get_summary(self, *, organizer_id: Optional[int] = None) -> dict[str, Any]:
        return dict(
            self.summary_by_org.get(
                organizer_id,
                {"active_events_count": 0, "average_occupancy_pct": 0.0},
            )
        )


def make_jwt(
    *,
    user_id: int,
    role: str,
    email: str = "user@ticketwave.pe",
    full_name: str = "Usuario Test",
    jti: Optional[str] = None,
    expired: bool = False,
) -> tuple[str, str]:
    token_jti = jti or str(uuid.uuid4())
    now_utc = datetime.now(timezone.utc)
    exp = now_utc - timedelta(minutes=5) if expired else now_utc + timedelta(hours=2)
    token = jwt.encode(
        {
            "sub": str(user_id),
            "jti": token_jti,
            "role": role,
            "email": email,
            "full_name": full_name,
            "iat": int(now_utc.timestamp()),
            "exp": int(exp.timestamp()),
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )
    return token, token_jti


def auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def test_env(tmp_path: Path):
    """Build a fresh isolated DB, temp upload dir, and mocked sibling clients per test."""
    test_engine = build_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=test_engine)
    seed_platform_settings(test_engine, PlatformSettings)
    TestSessionLocal = sessionmaker(
        bind=test_engine, autocommit=False, autoflush=False, expire_on_commit=False
    )

    fake_auth = FakeAuthGateway()
    fake_tickets = FakeTicketsGateway()
    fake_events = FakeEventsGateway()
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)

    def _override_db():
        db = TestSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_auth_client] = lambda: fake_auth
    app.dependency_overrides[get_tickets_client] = lambda: fake_tickets
    app.dependency_overrides[get_events_client] = lambda: fake_events
    app.dependency_overrides[get_upload_dir] = lambda: upload_dir

    with TestClient(app) as client:
        yield {
            "client": client,
            "db_factory": TestSessionLocal,
            "auth": fake_auth,
            "tickets": fake_tickets,
            "events": fake_events,
            "upload_dir": upload_dir,
        }

    app.dependency_overrides.clear()
    test_engine.dispose()

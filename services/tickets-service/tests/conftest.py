"""Shared pytest fixtures, isolated SQLite DB, and injectable sibling client fakes."""
from __future__ import annotations

import os
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

# Set deterministic test env vars BEFORE importing app modules
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-tickets-unit-tests"
os.environ["INTERNAL_SERVICE_TOKEN"] = "test-internal-token-123"
os.environ["SESSION_VALIDATION_MODE"] = "remote"
os.environ["ENABLE_EXPIRATION_WORKER"] = "false"

from app.clients.dependencies import get_auth_client, get_events_client, get_payments_client
from app.clients.protocols import (
    CapacityActionResult,
    CouponPreviewResult,
    SessionValidationResult,
    ZoneSnapshot,
)
from app.config import LIMA_TZ
from app.database import Base, get_db
from app.exceptions import BadRequestError, ConflictError, NotFoundError
from app.main import create_app
from app.utils.pdf_qr import ProducerBranding
from app.utils.time_utils import now_lima, quantize_money


class FakeAuthClient:
    """In-memory mock for auth-service session validation & audit ingestion."""

    def __init__(self) -> None:
        self.revoked_jtis: set[str] = set()
        self.audit_logs: list[dict[str, Any]] = []

    def validate_session(self, jti: str) -> SessionValidationResult:
        if jti in self.revoked_jtis:
            return SessionValidationResult(valid=False, reason="revoked")
        return SessionValidationResult(valid=True)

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
        self.audit_logs.append(
            {
                "action": action,
                "entity_type": entity_type,
                "entity_id": entity_id,
                "actor_user_id": actor_user_id,
                "actor_email": actor_email,
                "actor_role": actor_role,
                "details": details,
                "ip_address": ip_address,
            }
        )


class FakeEventsClient:
    """In-memory atomic capacity simulator mimicking events-service contracts."""

    def __init__(self) -> None:
        self.zones: dict[int, dict[str, Any]] = {
            1: {
                "zone_id": 1,
                "event_id": 100,
                "zone_name": "VIP",
                "unit_price": Decimal("120.00"),
                "total_capacity": 4,
                "sold_capacity": 0,
                "reserved_capacity": 0,
                "max_per_order": 3,
                "event_title": "Rock en Lima 2026",
                "event_status": "publicado",
                "event_start_at": datetime(2026, 12, 25, 20, 0, tzinfo=LIMA_TZ),
                "venue": "Estadio Nacional",
                "city": "Lima",
                "organizer_id": 20,
            },
            2: {
                "zone_id": 2,
                "event_id": 100,
                "zone_name": "General",
                "unit_price": Decimal("60.00"),
                "total_capacity": 10,
                "sold_capacity": 0,
                "reserved_capacity": 0,
                "max_per_order": 5,
                "event_title": "Rock en Lima 2026",
                "event_status": "publicado",
                "event_start_at": datetime(2026, 12, 25, 20, 0, tzinfo=LIMA_TZ),
                "venue": "Estadio Nacional",
                "city": "Lima",
                "organizer_id": 20,
            },
        }
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def get_zone_snapshot(self, zone_id: int) -> ZoneSnapshot:
        z = self.zones.get(zone_id)
        if not z:
            raise NotFoundError("La zona seleccionada no existe")
        avail = z["total_capacity"] - z["sold_capacity"] - z["reserved_capacity"]
        return ZoneSnapshot(
            zone_id=z["zone_id"],
            event_id=z["event_id"],
            zone_name=z["zone_name"],
            unit_price=quantize_money(z["unit_price"]),
            total_capacity=z["total_capacity"],
            sold_capacity=z["sold_capacity"],
            reserved_capacity=z["reserved_capacity"],
            available_capacity=avail,
            max_per_order=z["max_per_order"],
            event_title=z["event_title"],
            event_status=z["event_status"],
            event_start_at=z["event_start_at"],
            venue=z["venue"],
            city=z["city"],
            organizer_id=z["organizer_id"],
        )

    def _sync_event_status(self, event_id: int) -> str:
        event_zones = [z for z in self.zones.values() if z["event_id"] == event_id]
        total_avail = sum(
            z["total_capacity"] - z["sold_capacity"] - z["reserved_capacity"] for z in event_zones
        )
        cur_status = event_zones[0]["event_status"]
        if cur_status == "publicado" and total_avail == 0:
            for z in event_zones:
                z["event_status"] = "agotado"
            return "agotado"
        if cur_status == "agotado" and total_avail > 0:
            for z in event_zones:
                z["event_status"] = "publicado"
            return "publicado"
        return cur_status

    def reserve_capacity(
        self, zone_id: int, quantity: int, order_id: int | None = None
    ) -> CapacityActionResult:
        self.calls.append(("reserve", {"zone_id": zone_id, "quantity": quantity, "order_id": order_id}))
        z = self.zones.get(zone_id)
        if not z:
            raise NotFoundError("Zona no encontrada")
        if z["event_status"] != "publicado":
            raise ConflictError("El evento no está publicado")
        avail = z["total_capacity"] - z["sold_capacity"] - z["reserved_capacity"]
        if avail < quantity:
            raise ConflictError("Aforo insuficiente en la zona seleccionada")
        z["reserved_capacity"] += quantity
        new_status = self._sync_event_status(z["event_id"])
        new_avail = z["total_capacity"] - z["sold_capacity"] - z["reserved_capacity"]
        return CapacityActionResult(
            zone_id=zone_id,
            event_id=z["event_id"],
            released=False,
            available_capacity=new_avail,
            event_status=new_status,
        )

    def confirm_sale(self, zone_id: int, quantity: int, order_id: int) -> CapacityActionResult:
        self.calls.append(
            ("confirm_sale", {"zone_id": zone_id, "quantity": quantity, "order_id": order_id})
        )
        z = self.zones[zone_id]
        z["reserved_capacity"] = max(0, z["reserved_capacity"] - quantity)
        z["sold_capacity"] += quantity
        avail = z["total_capacity"] - z["sold_capacity"] - z["reserved_capacity"]
        return CapacityActionResult(
            zone_id=zone_id,
            event_id=z["event_id"],
            released=False,
            available_capacity=avail,
            event_status=z["event_status"],
        )

    def release_capacity(
        self, zone_id: int, quantity: int, order_id: int | None, source: str
    ) -> CapacityActionResult:
        self.calls.append(
            (
                "release",
                {"zone_id": zone_id, "quantity": quantity, "order_id": order_id, "source": source},
            )
        )
        z = self.zones[zone_id]
        if source == "refund":
            if z["event_status"] == "finalizado":
                avail = z["total_capacity"] - z["sold_capacity"] - z["reserved_capacity"]
                return CapacityActionResult(
                    zone_id=zone_id,
                    event_id=z["event_id"],
                    released=False,
                    available_capacity=avail,
                    event_status=z["event_status"],
                    reason="event_finished",
                )
            z["sold_capacity"] = max(0, z["sold_capacity"] - quantity)
        else:
            z["reserved_capacity"] = max(0, z["reserved_capacity"] - quantity)

        new_status = self._sync_event_status(z["event_id"])
        avail = z["total_capacity"] - z["sold_capacity"] - z["reserved_capacity"]
        return CapacityActionResult(
            zone_id=zone_id,
            event_id=z["event_id"],
            released=True,
            available_capacity=avail,
            event_status=new_status,
        )


class FakePaymentsClient:
    """In-memory mock for coupon preview and producer commercial branding."""

    def __init__(self) -> None:
        self.coupons: dict[str, dict[str, Any]] = {
            "DESC20": {"type": "percentage", "value": Decimal("20")},
            "MENOS30": {"type": "fixed", "value": Decimal("30.00")},
        }
        self.branding = ProducerBranding(
            business_name="Productora Andina SAC",
            ruc="20609998881",
            phone="987654321",
            address="Av. Larco 450, Miraflores, Lima",
            support_email="hola@andina.pe",
        )
        self.fail_branding = False

    def preview_coupon(
        self, code: str, subtotal: Decimal, event_id: int | None = None
    ) -> CouponPreviewResult:
        spec = self.coupons.get(code.strip().upper())
        if not spec:
            raise BadRequestError("Cupón promocional inválido o vencido")
        if spec["type"] == "percentage":
            discount = quantize_money(subtotal * spec["value"] / Decimal("100"))
        else:
            discount = min(subtotal, quantize_money(spec["value"]))
        return CouponPreviewResult(
            valid=True,
            discount_amount=discount,
            final_amount=quantize_money(subtotal - discount),
        )

    def get_producer_branding(self) -> ProducerBranding:
        if self.fail_branding:
            return ProducerBranding()
        return self.branding


def make_jwt(
    *,
    user_id: int,
    role: str,
    email: str,
    full_name: str,
    jti: str = "session-jti-001",
    expires_delta_minutes: int = 60,
) -> str:
    now = now_lima()
    payload = {
        "sub": str(user_id),
        "jti": jti,
        "role": role,
        "email": email,
        "full_name": full_name,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=expires_delta_minutes)).timestamp()),
    }
    return jwt.encode(payload, os.environ["JWT_SECRET_KEY"], algorithm="HS256")


def auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


INTERNAL_HEADERS = {"X-Internal-Token": os.environ["INTERNAL_SERVICE_TOKEN"]}


@pytest.fixture()
def db_session() -> Session:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def fake_auth() -> FakeAuthClient:
    return FakeAuthClient()


@pytest.fixture()
def fake_events() -> FakeEventsClient:
    return FakeEventsClient()


@pytest.fixture()
def fake_payments() -> FakePaymentsClient:
    return FakePaymentsClient()


@pytest.fixture()
def client(
    db_session: Session,
    fake_auth: FakeAuthClient,
    fake_events: FakeEventsClient,
    fake_payments: FakePaymentsClient,
) -> TestClient:
    app = create_app()

    def _override_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_auth_client] = lambda: fake_auth
    app.dependency_overrides[get_events_client] = lambda: fake_events
    app.dependency_overrides[get_payments_client] = lambda: fake_payments

    with TestClient(app) as tc:
        yield tc


@pytest.fixture()
def tokens() -> dict[str, str]:
    return {
        "admin": make_jwt(
            user_id=1, role="admin", email="admin@ticketwave.pe", full_name="Admin Principal", jti="jti-admin"
        ),
        "organizer": make_jwt(
            user_id=20, role="organizador", email="org@ticketwave.pe", full_name="Organizador Lima", jti="jti-org"
        ),
        "other_organizer": make_jwt(
            user_id=21, role="organizador", email="org2@ticketwave.pe", full_name="Otro Org", jti="jti-org2"
        ),
        "validator": make_jwt(
            user_id=30, role="validador", email="puerta@ticketwave.pe", full_name="Validador Puerta 1", jti="jti-val"
        ),
        "buyer_a": make_jwt(
            user_id=40, role="comprador", email="ana@gmail.com", full_name="Ana Quispe", jti="jti-buyer-a"
        ),
        "buyer_b": make_jwt(
            user_id=41, role="comprador", email="luis@gmail.com", full_name="Luis Torres", jti="jti-buyer-b"
        ),
    }

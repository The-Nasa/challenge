"""Shared pytest fixtures for isolated events-service unit tests."""
from __future__ import annotations

import uuid
from collections.abc import Generator
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.clients.auth_client import AuditLogEntry, BasicUserInfo, SessionValidationResult
from app.config import Settings, get_settings
from app.database import Base, build_engine, get_db
from app.dependencies import get_auth_client
from app.main import app

TEST_JWT_SECRET = "test-secret-events-unit-suite-012345"
TEST_INTERNAL_TOKEN = "test-internal-token-events"


class FakeAuthClient:
    """In-memory AuthClientProtocol double for fast, isolated tests."""

    def __init__(self) -> None:
        self.revoked_jtis: set[str] = set()
        self.audit_logs: list[AuditLogEntry] = []
        self.users: dict[int, BasicUserInfo] = {
            1: BasicUserInfo(id=1, full_name="Admin TicketWave", email="admin@ticketwave.pe", role="admin"),
            2: BasicUserInfo(id=2, full_name="Org Uno", email="org1@ticketwave.pe", role="organizador"),
            3: BasicUserInfo(id=3, full_name="Org Dos", email="org2@ticketwave.pe", role="organizador"),
            4: BasicUserInfo(id=4, full_name="Validador Puerta", email="val@ticketwave.pe", role="validador"),
            5: BasicUserInfo(id=5, full_name="Comprador Peru", email="buyer@ticketwave.pe", role="comprador"),
        }
        self.validate_calls: list[str] = []

    def validate_session(self, jti: str, request_id: str | None = None) -> SessionValidationResult:
        self.validate_calls.append(jti)
        if jti in self.revoked_jtis:
            return SessionValidationResult(valid=False, reason="revoked_or_inactive")
        return SessionValidationResult(valid=True)

    def emit_audit_log(self, entry: AuditLogEntry, request_id: str | None = None) -> None:
        self.audit_logs.append(entry)

    def get_user_basic(self, user_id: int, request_id: str | None = None) -> BasicUserInfo | None:
        return self.users.get(user_id)


def make_jwt(
    *,
    user_id: int,
    role: str,
    email: str,
    full_name: str,
    jti: str | None = None,
    expires_delta: timedelta = timedelta(hours=2),
    secret: str = TEST_JWT_SECRET,
) -> str:
    """Mint a signed HS256 JWT matching TicketWave auth-service claims."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "jti": jti or uuid.uuid4().hex,
        "role": role,
        "email": email,
        "full_name": full_name,
        "iat": int(now.timestamp()),
        "exp": int((now + expires_delta).timestamp()),
    }
    return jwt.encode(payload, secret, algorithm="HS256")


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def internal_headers(token: str = TEST_INTERNAL_TOKEN) -> dict[str, str]:
    return {"X-Internal-Token": token}


def sample_event_payload(**overrides) -> dict:
    """Return a valid EventCreate payload with default zones."""
    base = {
        "title": "Concierto Rock en Lima 2026",
        "description": "Gran festival de rock peruano e internacional en vivo.",
        "category": "concierto",
        "start_at": "2026-12-20T20:00:00-05:00",
        "end_at": "2026-12-20T23:30:00-05:00",
        "venue": "Estadio Nacional",
        "address": "Calle José Díaz s/n, Cercado de Lima",
        "city": "Lima",
        "status": "publicado",
        "zones": [
            {
                "name": "VIP",
                "price": 250.50,
                "total_capacity": 10,
                "max_per_order": 4,
            },
            {
                "name": "General",
                "price": 100.00,
                "total_capacity": 20,
                "max_per_order": 6,
            },
        ],
    }
    base.update(overrides)
    return base


@pytest.fixture()
def fake_auth_client() -> FakeAuthClient:
    return FakeAuthClient()


@pytest.fixture()
def test_settings(tmp_path: Path) -> Settings:
    return Settings(
        service_name="events-service",
        service_version="2.0.0",
        database_url="sqlite:///:memory:",
        jwt_secret_key=TEST_JWT_SECRET,
        jwt_algorithm="HS256",
        internal_service_token=TEST_INTERNAL_TOKEN,
        auth_service_url="http://auth-service:8000",
        session_validation_mode="remote",
        upload_dir=tmp_path / "uploads",
        max_upload_size_bytes=5 * 1024 * 1024,
        log_level="WARNING",
        http_connect_timeout=1.0,
        http_read_timeout=2.0,
    )


@pytest.fixture()
def db_session_factory():
    test_engine = build_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=test_engine)
    factory = sessionmaker(bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False)
    yield factory
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()


@pytest.fixture()
def client(
    db_session_factory,
    test_settings: Settings,
    fake_auth_client: FakeAuthClient,
) -> Generator[TestClient, None, None]:
    def _override_db() -> Generator[Session, None, None]:
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_auth_client] = lambda: fake_auth_client

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


@pytest.fixture()
def admin_headers() -> dict[str, str]:
    return auth_headers(make_jwt(user_id=1, role="admin", email="admin@ticketwave.pe", full_name="Admin TicketWave"))


@pytest.fixture()
def org1_headers() -> dict[str, str]:
    return auth_headers(make_jwt(user_id=2, role="organizador", email="org1@ticketwave.pe", full_name="Org Uno"))


@pytest.fixture()
def org2_headers() -> dict[str, str]:
    return auth_headers(make_jwt(user_id=3, role="organizador", email="org2@ticketwave.pe", full_name="Org Dos"))


@pytest.fixture()
def validator_headers() -> dict[str, str]:
    return auth_headers(make_jwt(user_id=4, role="validador", email="val@ticketwave.pe", full_name="Validador Puerta"))


@pytest.fixture()
def buyer_headers() -> dict[str, str]:
    return auth_headers(make_jwt(user_id=5, role="comprador", email="buyer@ticketwave.pe", full_name="Comprador Peru"))

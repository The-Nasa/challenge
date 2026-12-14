"""Shared pytest fixtures for auth-service (isolated in-memory SQLite)."""
from __future__ import annotations

import os
from collections.abc import Generator

# Configure safe isolated test environment before importing app modules
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["JWT_SECRET_KEY"] = "test-secret-auth-service-unit-tests"
os.environ["INTERNAL_SERVICE_TOKEN"] = "test-internal-token-auth-service"
os.environ["BCRYPT_ROUNDS"] = "4"
os.environ["ADMIN_EMAIL"] = "admin@ticketwave.pe"
os.environ["ADMIN_PASSWORD"] = "Admin1234"
os.environ["ADMIN_FULL_NAME"] = "Administrador TicketWave"
os.environ["ADMIN_DNI"] = "00000001"
os.environ["ADMIN_PHONE"] = "900000001"
os.environ["EXPOSE_RESET_TOKEN"] = "true"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings
from app.database import Base, build_engine, get_db
from app.main import create_app
from app.services.auth_service import AuthDomainService


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """Yield a fresh in-memory SQLite database session per test."""
    test_engine = build_engine("sqlite:///:memory:")
    import app.models  # noqa: F401

    Base.metadata.create_all(bind=test_engine)
    testing_session_local = sessionmaker(
        bind=test_engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )
    session = testing_session_local()
    AuthDomainService.seed_initial_admin(session)
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """FastAPI TestClient wired to the isolated per-test SQLite session."""
    app = create_app()

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def admin_auth(client: TestClient) -> dict:
    """Authenticate as seeded admin and return token response payload."""
    res = client.post(
        "/api/auth/login",
        json={"email": settings.admin_email, "password": settings.admin_password},
    )
    assert res.status_code == 200, res.text
    return res.json()


@pytest.fixture()
def admin_headers(admin_auth: dict) -> dict[str, str]:
    return {"Authorization": f"Bearer {admin_auth['access_token']}"}


@pytest.fixture()
def internal_headers() -> dict[str, str]:
    return {"X-Internal-Token": settings.internal_service_token}


def register_buyer(
    client: TestClient,
    *,
    full_name: str = "María López",
    dni: str = "71234567",
    phone: str = "987654321",
    email: str = "maria@example.com",
    password: str = "ClaveSegura123",
) -> dict:
    """Helper to register a buyer and return AuthTokenResponse dict."""
    res = client.post(
        "/api/auth/register",
        json={
            "full_name": full_name,
            "dni": dni,
            "phone": phone,
            "email": email,
            "password": password,
        },
    )
    assert res.status_code == 201, res.text
    return res.json()

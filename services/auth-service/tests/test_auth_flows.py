"""Unit tests for RF-01 (register/login/me), RF-07 (validation/uniqueness), and admin seed."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import DEFAULT_BCRYPT_ROUNDS
from app.models import User
from app.security import decode_access_token, hash_password, verify_password
from app.services.auth_service import AuthDomainService
from tests.conftest import register_buyer


def test_register_buyer_success_and_me(client: TestClient, db_session: Session) -> None:
    payload = register_buyer(client, email="  MARIA.LOPEZ@Example.COM  ")
    assert payload["token_type"] == "bearer"
    assert payload["expires_in_minutes"] == 30
    user_data = payload["user"]
    assert user_data["role"] == "comprador"
    assert user_data["email"] == "maria.lopez@example.com"
    assert user_data["dni"] == "71234567"
    assert user_data["phone"] == "987654321"
    assert "password_hash" not in user_data

    # Verify JWT claims
    claims = decode_access_token(payload["access_token"])
    assert claims["sub"] == str(user_data["id"])
    assert claims["role"] == "comprador"
    assert claims["email"] == "maria.lopez@example.com"
    assert claims["full_name"] == "María López"
    assert claims["jti"]

    # Verify bcrypt hash in DB (never plaintext)
    db_user = db_session.scalar(select(User).where(User.email == "maria.lopez@example.com"))
    assert db_user is not None
    assert db_user.password_hash.startswith("$2b$")
    assert verify_password("ClaveSegura123", db_user.password_hash)

    # Verify /api/auth/me
    me_res = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {payload['access_token']}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "maria.lopez@example.com"


def test_register_rejects_privileged_role_injection(client: TestClient) -> None:
    res = client.post(
        "/api/auth/register",
        json={
            "full_name": "Hacker Intento",
            "dni": "72222222",
            "phone": "922222222",
            "email": "hacker@example.com",
            "password": "Password123",
            "role": "admin",
        },
    )
    assert res.status_code == 422


@pytest.mark.parametrize(
    "field,value",
    [
        ("dni", "1234567"),      # 7 digits
        ("dni", "123456789"),    # 9 digits
        ("dni", "1234567A"),     # non-numeric
        ("phone", "98765432"),   # 8 digits
        ("phone", "9876543210"), # 10 digits
        ("phone", "98765432X"),  # non-numeric
        ("email", "not-an-email"),
        ("password", "short1"),  # < 8 chars
        ("password", "onlyletters"),  # missing digit
        ("password", "12345678"),     # missing letter
        ("full_name", "Ab"),     # < 3 chars
    ],
)
def test_register_format_validations_rf07(client: TestClient, field: str, value: str) -> None:
    data = {
        "full_name": "Juan Pérez",
        "dni": "73333333",
        "phone": "933333333",
        "email": "juan@example.com",
        "password": "Password123",
    }
    data[field] = value
    res = client.post("/api/auth/register", json=data)
    assert res.status_code == 422


def test_register_duplicate_email_dni_phone_returns_409(client: TestClient) -> None:
    register_buyer(
        client,
        dni="74444444",
        phone="944444444",
        email="unico@example.com",
    )

    dup_email = client.post(
        "/api/auth/register",
        json={
            "full_name": "Otro Usuario",
            "dni": "74444445",
            "phone": "944444445",
            "email": "UNICO@example.com",
            "password": "Password123",
        },
    )
    assert dup_email.status_code == 409
    assert dup_email.json()["code"] == "DUPLICATE_EMAIL"

    dup_dni = client.post(
        "/api/auth/register",
        json={
            "full_name": "Otro Usuario",
            "dni": "74444444",
            "phone": "944444446",
            "email": "otro1@example.com",
            "password": "Password123",
        },
    )
    assert dup_dni.status_code == 409
    assert dup_dni.json()["code"] == "DUPLICATE_DNI"

    dup_phone = client.post(
        "/api/auth/register",
        json={
            "full_name": "Otro Usuario",
            "dni": "74444446",
            "phone": "944444444",
            "email": "otro2@example.com",
            "password": "Password123",
        },
    )
    assert dup_phone.status_code == 409
    assert dup_phone.json()["code"] == "DUPLICATE_PHONE"


def test_login_success_and_invalid_credentials(client: TestClient) -> None:
    register_buyer(client, dni="75555555", phone="955555555", email="ana@example.com", password="AnaPassword1")

    ok = client.post("/api/auth/login", json={"email": "ANA@example.com", "password": "AnaPassword1"})
    assert ok.status_code == 200
    assert ok.json()["user"]["email"] == "ana@example.com"

    bad_email = client.post("/api/auth/login", json={"email": "noexiste@example.com", "password": "AnaPassword1"})
    assert bad_email.status_code == 401
    assert bad_email.json()["code"] == "INVALID_CREDENTIALS"

    bad_pass = client.post("/api/auth/login", json={"email": "ana@example.com", "password": "WrongPassword"})
    assert bad_pass.status_code == 401
    assert bad_pass.json()["code"] == "INVALID_CREDENTIALS"


def test_me_requires_valid_bearer_token(client: TestClient) -> None:
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"}).status_code == 401


def test_admin_seed_is_idempotent_and_default_bcrypt_rounds_is_12(db_session: Session) -> None:
    first = AuthDomainService.seed_initial_admin(db_session)
    second = AuthDomainService.seed_initial_admin(db_session)
    assert first is not None and second is not None
    assert first.id == second.id
    assert DEFAULT_BCRYPT_ROUNDS == 12
    hashed = hash_password("TestPass123", rounds=12)
    assert hashed.startswith("$2b$12$")

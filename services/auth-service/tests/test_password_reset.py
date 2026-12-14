"""Unit tests for RF-03 (forgot-password and single-use SHA-256 reset-password)."""
from __future__ import annotations

from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import PasswordResetToken
from app.security import hash_reset_token
from app.utils.time_utils import utc_now
from tests.conftest import register_buyer


def test_password_reset_single_use_and_session_revocation(
    client: TestClient,
    db_session: Session,
) -> None:
    buyer = register_buyer(
        client,
        dni="77111111",
        phone="971111111",
        email="resetme@example.com",
        password="OldPassword1",
    )
    old_token = buyer["access_token"]
    old_headers = {"Authorization": f"Bearer {old_token}"}
    assert client.get("/api/auth/me", headers=old_headers).status_code == 200

    # Request reset token
    forgot_res = client.post("/api/auth/forgot-password", json={"email": "resetme@example.com"})
    assert forgot_res.status_code == 200
    raw_token = forgot_res.json()["reset_token"]
    assert raw_token and len(raw_token) >= 32

    # Ensure DB stores SHA-256 hash, never raw token
    token_row = db_session.scalar(
        select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_reset_token(raw_token))
    )
    assert token_row is not None
    assert token_row.token_hash != raw_token
    assert token_row.used_at is None

    # Reset password succeeds
    reset_res = client.post(
        "/api/auth/reset-password",
        json={"token": raw_token, "new_password": "NewPassword9"},
    )
    assert reset_res.status_code == 200

    # Second attempt with same token fails with 400
    reuse_res = client.post(
        "/api/auth/reset-password",
        json={"token": raw_token, "new_password": "AnotherPass9"},
    )
    assert reuse_res.status_code == 400
    assert reuse_res.json()["code"] == "INVALID_RESET_TOKEN"

    # Prior session was revoked
    assert client.get("/api/auth/me", headers=old_headers).status_code == 401

    # Old password fails, new password succeeds
    assert client.post(
        "/api/auth/login",
        json={"email": "resetme@example.com", "password": "OldPassword1"},
    ).status_code == 401
    assert client.post(
        "/api/auth/login",
        json={"email": "resetme@example.com", "password": "NewPassword9"},
    ).status_code == 200


def test_password_reset_rejects_expired_and_invalid_tokens(
    client: TestClient,
    db_session: Session,
) -> None:
    register_buyer(client, dni="77222222", phone="972222222", email="expiredreset@example.com")
    forgot_res = client.post("/api/auth/forgot-password", json={"email": "expiredreset@example.com"})
    raw_token = forgot_res.json()["reset_token"]

    token_row = db_session.scalar(
        select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_reset_token(raw_token))
    )
    assert token_row is not None
    token_row.expires_at = utc_now() - timedelta(minutes=1)
    db_session.commit()

    expired_res = client.post(
        "/api/auth/reset-password",
        json={"token": raw_token, "new_password": "NewPassword9"},
    )
    assert expired_res.status_code == 400

    invalid_res = client.post(
        "/api/auth/reset-password",
        json={"token": "completely-invalid-token", "new_password": "NewPassword9"},
    )
    assert invalid_res.status_code == 400


def test_forgot_password_unknown_email_returns_200_without_token(client: TestClient) -> None:
    res = client.post("/api/auth/forgot-password", json={"email": "nobody@example.com"})
    assert res.status_code == 200
    assert res.json()["reset_token"] is None

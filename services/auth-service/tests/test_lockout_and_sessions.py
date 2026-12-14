"""Unit tests for RF-02 (logout revocation + 30-min inactivity) and RF-06 (5-attempt 423 lockout)."""
from __future__ import annotations

from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User, UserSession
from app.security import decode_access_token
from app.utils.time_utils import utc_now
from tests.conftest import register_buyer


def test_five_failed_logins_trigger_423_lockout_and_admin_unlock(
    client: TestClient,
    admin_headers: dict[str, str],
    db_session: Session,
) -> None:
    buyer = register_buyer(
        client,
        dni="76111111",
        phone="961111111",
        email="lockme@example.com",
        password="CorrectPass1",
    )
    user_id = buyer["user"]["id"]

    # Attempts 1..4 return 401
    for attempt in range(1, 5):
        res = client.post(
            "/api/auth/login",
            json={"email": "lockme@example.com", "password": f"WrongPass{attempt}"},
        )
        assert res.status_code == 401, f"Attempt {attempt} should return 401"

    # Attempt 5 locks the account -> 423 Locked
    res5 = client.post(
        "/api/auth/login",
        json={"email": "lockme@example.com", "password": "WrongPass5"},
    )
    assert res5.status_code == 423
    assert res5.json()["code"] == "ACCOUNT_LOCKED"

    # Even the correct password returns 423 while locked
    res_while_locked = client.post(
        "/api/auth/login",
        json={"email": "lockme@example.com", "password": "CorrectPass1"},
    )
    assert res_while_locked.status_code == 423
    assert "minuto" in res_while_locked.json()["detail"].lower()

    # Admin unlocks the account
    unlock_res = client.post(f"/api/auth/users/{user_id}/unlock", headers=admin_headers)
    assert unlock_res.status_code == 200
    assert unlock_res.json()["failed_login_attempts"] == 0
    assert unlock_res.json()["locked_until"] is None

    # User can now login again
    ok_res = client.post(
        "/api/auth/login",
        json={"email": "lockme@example.com", "password": "CorrectPass1"},
    )
    assert ok_res.status_code == 200

    # Verify AUTH_ACCOUNT_LOCKED audit log was recorded
    audit_res = client.get("/api/auth/audit-logs?action=AUTH_ACCOUNT_LOCKED", headers=admin_headers)
    assert audit_res.status_code == 200
    assert any(log["entity_id"] == str(user_id) for log in audit_res.json())


def test_lockout_automatically_expires_after_15_minutes(
    client: TestClient,
    db_session: Session,
) -> None:
    buyer = register_buyer(
        client,
        dni="76222222",
        phone="962222222",
        email="expirelock@example.com",
        password="CorrectPass1",
    )
    for _ in range(5):
        client.post("/api/auth/login", json={"email": "expirelock@example.com", "password": "BadPassword"})

    db_user = db_session.get(User, buyer["user"]["id"])
    assert db_user is not None
    db_user.locked_until = utc_now() - timedelta(minutes=1)
    db_session.commit()

    # Wrong password after lockout expiration starts fresh at attempt 1 (401, not 423)
    retry_wrong = client.post(
        "/api/auth/login",
        json={"email": "expirelock@example.com", "password": "BadPassword"},
    )
    assert retry_wrong.status_code == 401
    db_session.refresh(db_user)
    assert db_user.failed_login_attempts == 1

    # Correct password succeeds and resets attempts
    ok = client.post(
        "/api/auth/login",
        json={"email": "expirelock@example.com", "password": "CorrectPass1"},
    )
    assert ok.status_code == 200


def test_logout_revokes_session_real_rf02(
    client: TestClient,
    internal_headers: dict[str, str],
) -> None:
    buyer = register_buyer(client, dni="76333333", phone="963333333", email="logout@example.com")
    token = buyer["access_token"]
    jti = decode_access_token(token)["jti"]
    headers = {"Authorization": f"Bearer {token}"}

    # Valid before logout
    assert client.get("/api/auth/me", headers=headers).status_code == 200

    # Logout revokes session
    logout_res = client.post("/api/auth/logout", headers=headers)
    assert logout_res.status_code == 200

    # Subsequent calls fail with 401
    assert client.get("/api/auth/me", headers=headers).status_code == 401

    # Internal session validation reports revoked
    val_res = client.post(
        "/api/auth/internal/sessions/validate",
        json={"jti": jti},
        headers=internal_headers,
    )
    assert val_res.status_code == 200
    assert val_res.json()["valid"] is False
    assert val_res.json()["reason"] == "session_revoked"


def test_session_expires_after_30_minutes_inactivity_rf02(
    client: TestClient,
    db_session: Session,
    internal_headers: dict[str, str],
) -> None:
    buyer = register_buyer(client, dni="76444444", phone="964444444", email="inactive30@example.com")
    token = buyer["access_token"]
    jti = decode_access_token(token)["jti"]
    headers = {"Authorization": f"Bearer {token}"}

    # Backdate last_activity_at to 31 minutes ago
    session_row = db_session.scalar(select(UserSession).where(UserSession.jti == jti))
    assert session_row is not None
    session_row.last_activity_at = utc_now() - timedelta(minutes=31)
    db_session.commit()

    # /api/auth/me rejects with 401
    me_res = client.get("/api/auth/me", headers=headers)
    assert me_res.status_code == 401
    assert me_res.json()["code"] == "SESSION_INACTIVE"

    # Session is now marked revoked in DB
    db_session.refresh(session_row)
    assert session_row.is_revoked is True

    # Internal validation also returns valid=False
    val_res = client.post(
        "/api/auth/internal/sessions/validate",
        json={"jti": jti},
        headers=internal_headers,
    )
    assert val_res.status_code == 200
    assert val_res.json()["valid"] is False


def test_inactive_user_cannot_login(
    client: TestClient,
    admin_headers: dict[str, str],
) -> None:
    buyer = register_buyer(
        client,
        dni="76555555",
        phone="965555555",
        email="disabled@example.com",
        password="Password123",
    )
    user_id = buyer["user"]["id"]
    token = buyer["access_token"]

    patch_res = client.patch(
        f"/api/auth/users/{user_id}",
        json={"is_active": False},
        headers=admin_headers,
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["is_active"] is False

    # Existing session was revoked on deactivation
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401

    # Login returns 403 Forbidden
    login_res = client.post(
        "/api/auth/login",
        json={"email": "disabled@example.com", "password": "Password123"},
    )
    assert login_res.status_code == 403
    assert login_res.json()["code"] == "ACCOUNT_INACTIVE"

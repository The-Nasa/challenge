from __future__ import annotations

from datetime import timedelta

import jwt
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import PasswordResetToken, User, UserSession
from app.security import hash_reset_token
from app.utils.time_utils import ensure_utc, now_utc


# ---------------------------------------------------------------------------
# TC-AUTH-01 & TC-SEC-01: Login válido y verificación de hash bcrypt en DB
# ---------------------------------------------------------------------------


def test_login_valid_admin_and_bcrypt_hash(client: TestClient, db_session: Session):
    admin = db_session.scalar(select(User).where(User.email == settings.seed_admin_email))
    assert admin is not None
    # TC-SEC-01: hash bcrypt válido, nunca texto plano
    assert admin.password_hash.startswith("$2b$")
    assert settings.seed_admin_password not in admin.password_hash

    resp = client.post(
        "/api/v1/auth/login",
        json={"email": settings.seed_admin_email, "password": settings.seed_admin_password},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in_minutes"] == 30
    assert body["user"]["role"] == "admin"
    assert body["user"]["email"] == settings.seed_admin_email

    # Verifica sesión creada en user_sessions
    payload = jwt.decode(body["access_token"], settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    session_row = db_session.get(UserSession, payload["sid"])
    assert session_row is not None
    assert session_row.user_id == admin.id
    assert session_row.revoked_at is None

    # /auth/me responde 200 con datos de usuario
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200
    assert me.json()["email"] == settings.seed_admin_email
    assert me.json()["session_expires_at"] is not None


# ---------------------------------------------------------------------------
# TC-AUTH-02 & TC-AUTH-08: Contraseña inválida y bloqueo tras 5 intentos (423)
# ---------------------------------------------------------------------------


def test_login_failure_and_5_attempts_lockout_423(client: TestClient, db_session: Session):
    for attempt in range(1, 5):
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": settings.seed_admin_email, "password": f"WrongPass{attempt}!"},
        )
        assert resp.status_code == 401
        db_session.expire_all()
        user = db_session.scalar(select(User).where(User.email == settings.seed_admin_email))
        assert user.failed_login_attempts == attempt
        assert user.locked_until is None

    # 5to intento fallido -> 423 Locked
    resp5 = client.post(
        "/api/v1/auth/login",
        json={"email": settings.seed_admin_email, "password": "WrongPass5!"},
    )
    assert resp5.status_code == 423
    assert resp5.json().get("code") == "ACCOUNT_LOCKED"

    # 6to intento incluso con contraseña correcta -> sigue 423 Locked
    resp6 = client.post(
        "/api/v1/auth/login",
        json={"email": settings.seed_admin_email, "password": settings.seed_admin_password},
    )
    assert resp6.status_code == 423
    assert resp6.json().get("code") == "ACCOUNT_LOCKED"


# ---------------------------------------------------------------------------
# TC-AUTH-03: Logout revoca token
# ---------------------------------------------------------------------------


def test_logout_revokes_session_token(client: TestClient, admin_headers: dict[str, str]):
    resp_logout = client.post("/api/v1/auth/logout", headers=admin_headers)
    assert resp_logout.status_code == 200

    # Reutilizar el token revocado debe fallar con 401
    resp_me = client.get("/api/v1/auth/me", headers=admin_headers)
    assert resp_me.status_code == 401
    assert resp_me.json().get("code") == "SESSION_EXPIRED"


# ---------------------------------------------------------------------------
# TC-AUTH-04: Expiración de sesión tras 30 min de inactividad + renovación deslizante
# ---------------------------------------------------------------------------


def test_session_30_min_inactivity_expiration_and_sliding_renewal(
    client: TestClient,
    admin_login: dict,
    db_session: Session,
):
    token = admin_login["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    sid = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])["sid"]

    # 1. Actividad dentro de los 30 min (ej. 10 min atrás) debe renovar y permitir acceso
    sess = db_session.get(UserSession, sid)
    assert sess is not None
    past_10 = now_utc() - timedelta(minutes=10)
    sess.last_activity_at = past_10
    sess.expires_at = past_10 + timedelta(minutes=30)
    db_session.commit()

    resp_ok = client.get("/api/v1/auth/me", headers=headers)
    assert resp_ok.status_code == 200
    db_session.expire_all()
    sess_renewed = db_session.get(UserSession, sid)
    assert ensure_utc(sess_renewed.expires_at) > past_10 + timedelta(minutes=30)

    # 2. Inactividad > 30 min (31 minutos atrás) debe expirar sesión -> 401 SESSION_EXPIRED
    past_31 = now_utc() - timedelta(minutes=31)
    sess_renewed.last_activity_at = past_31
    sess_renewed.expires_at = past_31 + timedelta(minutes=30)
    db_session.commit()

    resp_expired = client.get("/api/v1/auth/me", headers=headers)
    assert resp_expired.status_code == 401
    assert resp_expired.json().get("code") == "SESSION_EXPIRED"


# ---------------------------------------------------------------------------
# TC-AUTH-05: Flujo de recuperación de contraseña (RF-03)
# ---------------------------------------------------------------------------


def test_forgot_and_reset_password_flow(
    client: TestClient,
    operator_user: dict,
    db_session: Session,
):
    # Correo inexistente también responde 200 pero demo_reset_token es None (sin enumeración)
    resp_unknown = client.post("/api/v1/auth/forgot-password", json={"email": "noexiste@pension.local"})
    assert resp_unknown.status_code == 200
    assert resp_unknown.json()["demo_reset_token"] is None

    # Correo existente sin SMTP configurado retorna demo_reset_token
    resp_forgot = client.post("/api/v1/auth/forgot-password", json={"email": operator_user["email"]})
    assert resp_forgot.status_code == 200
    raw_token = resp_forgot.json()["demo_reset_token"]
    assert raw_token is not None and len(raw_token) >= 20

    # Token guardado como SHA-256 en DB (no en texto plano)
    expected_hash = hash_reset_token(raw_token)
    token_row = db_session.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == expected_hash))
    assert token_row is not None
    assert token_row.token_hash != raw_token
    assert token_row.used_at is None

    # Restablecer contraseña
    resp_reset = client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_token, "new_password": "NuevaPassword99!"},
    )
    assert resp_reset.status_code == 200

    db_session.expire_all()
    token_row_after = db_session.get(PasswordResetToken, token_row.id)
    assert token_row_after.used_at is not None

    # Reusar mismo token falla con 400
    resp_reuse = client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_token, "new_password": "OtraPassword99!"},
    )
    assert resp_reuse.status_code == 400

    # Login con contraseña anterior falla y con la nueva funciona
    resp_old = client.post(
        "/api/v1/auth/login",
        json={"email": operator_user["email"], "password": operator_user["raw_password"]},
    )
    assert resp_old.status_code == 401

    resp_new = client.post(
        "/api/v1/auth/login",
        json={"email": operator_user["email"], "password": "NuevaPassword99!"},
    )
    assert resp_new.status_code == 200


# ---------------------------------------------------------------------------
# TC-AUTH-06: Matriz RBAC (admin vs operador)
# ---------------------------------------------------------------------------


def test_rbac_operator_allowed_and_forbidden_routes(
    client: TestClient,
    operator_headers: dict[str, str],
):
    # Rutas permitidas para operador -> 200
    assert client.get("/api/v1/clients", headers=operator_headers).status_code == 200
    assert client.get("/api/v1/plans", headers=operator_headers).status_code == 200
    assert client.get("/api/v1/deliveries/daily", headers=operator_headers).status_code == 200
    assert client.get("/api/v1/deliveries", headers=operator_headers).status_code == 200
    assert client.get("/api/v1/menus/today", headers=operator_headers).status_code == 200
    assert client.get("/api/v1/menus/week", headers=operator_headers).status_code == 200
    assert client.get("/api/v1/business", headers=operator_headers).status_code == 200

    # Rutas exclusivas de admin -> 403 Forbidden
    forbidden_calls = [
        ("GET", "/api/v1/users", None),
        ("POST", "/api/v1/users", {"full_name": "Otro", "email": "x@x.com", "password": "Password1!", "role": "operador"}),
        ("POST", "/api/v1/clients", {"full_name": "Cli", "dni": "87654321", "phone": "987654321", "address": "Av 123"}),
        ("POST", "/api/v1/plans", {"name": "P", "price": 100, "duration_type": "semanal", "service_days": "lunes_a_viernes", "included_meals": "Almuerzo"}),
        ("GET", "/api/v1/subscriptions", None),
        ("POST", "/api/v1/subscriptions", {"client_id": 1, "plan_id": 1, "start_date": "2026-06-01"}),
        ("GET", "/api/v1/payments", None),
        ("POST", "/api/v1/payments", {"client_id": 1, "amount": 50, "method": "efectivo"}),
        ("GET", "/api/v1/payments/morosos", None),
        ("GET", "/api/v1/notifications", None),
        ("GET", "/api/v1/dashboard", None),
        ("GET", "/api/v1/reports/payments", None),
        ("GET", "/api/v1/reports/debts", None),
        ("GET", "/api/v1/reports/deliveries", None),
        ("PUT", "/api/v1/business", {"business_name": "Hack"}),
        ("GET", "/api/v1/audit-logs", None),
        ("GET", "/api/v1/backups", None),
        ("POST", "/api/v1/backups/run", None),
        ("PUT", "/api/v1/menus/2026-06-01", {"entrada": "A", "plato_fondo": "B", "bebida": "C", "postre": "D"}),
    ]
    for method, url, payload in forbidden_calls:
        resp = client.request(method, url, headers=operator_headers, json=payload)
        assert resp.status_code == 403, f"Expected 403 for operator on {method} {url}, got {resp.status_code}: {resp.text}"


# ---------------------------------------------------------------------------
# TC-AUTH-07: CRUD de usuarios y desactivación revoca sesiones (RF-05)
# ---------------------------------------------------------------------------


def test_admin_crud_users_and_deactivation_revokes_session(
    client: TestClient,
    admin_headers: dict[str, str],
    operator_user: dict,
    operator_headers: dict[str, str],
):
    # Listar usuarios incluye admin + operador
    resp_list = client.get("/api/v1/users", headers=admin_headers)
    assert resp_list.status_code == 200
    emails = [u["email"] for u in resp_list.json()]
    assert operator_user["email"] in emails

    # Editar operador
    resp_upd = client.put(
        f"/api/v1/users/{operator_user['id']}",
        headers=admin_headers,
        json={"full_name": "Operador Actualizado"},
    )
    assert resp_upd.status_code == 200
    assert resp_upd.json()["full_name"] == "Operador Actualizado"

    # Admin no puede desactivarse a sí mismo
    me_id = client.get("/api/v1/auth/me", headers=admin_headers).json()["id"]
    resp_self = client.patch(
        f"/api/v1/users/{me_id}/status",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert resp_self.status_code == 400

    # Desactivar operador -> revoca sesión activa e impide nuevo login
    resp_deact = client.patch(
        f"/api/v1/users/{operator_user['id']}/status",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert resp_deact.status_code == 200
    assert resp_deact.json()["is_active"] is False

    assert client.get("/api/v1/auth/me", headers=operator_headers).status_code == 401
    resp_relogin = client.post(
        "/api/v1/auth/login",
        json={"email": operator_user["email"], "password": operator_user["raw_password"]},
    )
    assert resp_relogin.status_code == 401


# ---------------------------------------------------------------------------
# TC-SEC-02, TC-SEC-03, Uploads & Backup Path Traversal
# ---------------------------------------------------------------------------


def test_private_endpoints_require_auth(client: TestClient):
    private_urls = [
        "/api/v1/auth/me",
        "/api/v1/users",
        "/api/v1/clients",
        "/api/v1/plans",
        "/api/v1/subscriptions",
        "/api/v1/payments",
        "/api/v1/deliveries/daily",
        "/api/v1/notifications",
        "/api/v1/dashboard",
        "/api/v1/reports/payments",
        "/api/v1/audit-logs",
        "/api/v1/backups",
    ]
    for url in private_urls:
        resp = client.get(url)
        assert resp.status_code == 401, f"Expected 401 without token on {url}, got {resp.status_code}"


def test_sql_injection_protection(
    client: TestClient,
    admin_headers: dict[str, str],
    make_client,
):
    make_client(full_name="Ana Torres", dni="11112222", phone="911112222")

    # SQLi en búsqueda de clientes -> tratado como literal, no retorna registros arbitrarios ni falla
    resp_sqli_search = client.get(
        "/api/v1/clients",
        headers=admin_headers,
        params={"search": "' OR 1=1 --"},
    )
    assert resp_sqli_search.status_code == 200
    assert resp_sqli_search.json() == []

    # SQLi en login -> rechazado (422 formato correo o 401 credenciales)
    resp_sqli_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@pension.local' OR '1'='1", "password": "x"},
    )
    assert resp_sqli_login.status_code in (401, 422)


def test_invalid_upload_rejected_and_backup_path_traversal_blocked(
    client: TestClient,
    admin_headers: dict[str, str],
    make_client,
    make_payment,
):
    cli = make_client()
    pay = make_payment(client_id=cli["id"], amount=50.00, method="efectivo")
    pay_id = pay["payment"]["id"]

    # 1. Subir archivo .exe o .txt como comprobante -> 400
    resp_exe = client.post(
        f"/api/v1/payments/{pay_id}/voucher",
        headers=admin_headers,
        files={"file": ("malware.exe", b"MZ\x90\x00not_an_image", "application/octet-stream")},
    )
    assert resp_exe.status_code == 400

    # 2. Subir archivo con MIME falsificado (dice image/png pero bytes son texto) -> 400 (magic bytes)
    resp_spoof = client.post(
        f"/api/v1/payments/{pay_id}/voucher",
        headers=admin_headers,
        files={"file": ("fake.png", b"this is plain text not png bytes", "image/png")},
    )
    assert resp_spoof.status_code == 400

    # 3. Subir archivo no-imagen en logo del negocio -> 400
    resp_logo_bad = client.post(
        "/api/v1/business/logo",
        headers=admin_headers,
        files={"file": ("shell.php", b"<?php system($_GET['c']); ?>", "text/plain")},
    )
    assert resp_logo_bad.status_code == 400

    # 4. Path traversal en descarga de backup -> rechazado con 400 o 404
    for bad_name in ("..%2Fpension.db", "../pension.db", "pension.db", "pension_backup_20260101_000000.db.sh"):
        resp_trav = client.get(f"/api/v1/backups/{bad_name}/download", headers=admin_headers)
        assert resp_trav.status_code in (400, 404), f"Expected 400/404 for {bad_name}, got {resp_trav.status_code}"

from __future__ import annotations

import base64
import sys
import zlib
import struct
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Callable, Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

# Ensure app/backend is importable regardless of pytest invocation cwd
BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import settings
from app.database import create_app_engine, get_db, init_db
from app.main import app, seed_initial_data


def _build_valid_1x1_png() -> bytes:
    """Genera un PNG válido 1x1 RGB (acepta magic bytes y Pillow/ReportLab)."""
    def _chunk(chunk_type: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)

    signature = b"\x89PNG\r\n\x1a\n"
    ihdr = _chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
    raw_scanline = b"\x00\x0f\x76\x6e"  # filter byte + 1 RGB pixel
    idat = _chunk(b"IDAT", zlib.compress(raw_scanline))
    iend = _chunk(b"IEND", b"")
    return signature + ihdr + idat + iend


# Minimal valid 1x1 JPEG image (base64)
_VALID_1X1_JPEG_B64 = (
    "/9j/4AAQSkZJRgABAQEASABIAAD/2wBDAP//////////////////////////////////////////"
    "////////////////////////////////////////////wgALCAABAAEBAREA/8QAFBABAAAAAAAA"
    "AAAAAAAAAAAAAP/aAAgBAQABPxA="
)


@pytest.fixture()
def fake_png_bytes() -> bytes:
    return _build_valid_1x1_png()


@pytest.fixture()
def fake_jpeg_bytes() -> bytes:
    return base64.b64decode(_VALID_1X1_JPEG_B64)


@pytest.fixture()
def test_env(tmp_path: Path) -> Generator[dict[str, Any], None, None]:
    """Crea una base de datos SQLite aislada y directorios temporales por cada test."""
    orig_data_dir = settings.data_dir
    orig_db_url = settings.database_url
    orig_backup_enabled = settings.backup_enabled
    orig_smtp_host = settings.smtp_host
    orig_login_max = settings.login_max_attempts
    orig_inactivity = settings.session_inactivity_minutes

    db_file = (tmp_path / "test_pension.db").resolve()
    db_url = f"sqlite:///{db_file.as_posix()}"

    settings.data_dir = tmp_path
    settings.database_url = db_url
    settings.backup_enabled = False
    settings.smtp_host = ""
    settings.ensure_directories()

    test_engine = create_app_engine(db_url)
    TestingSessionLocal = sessionmaker(
        bind=test_engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
        class_=Session,
    )

    init_db(bind_engine=test_engine)
    with TestingSessionLocal() as seed_db:
        seed_initial_data(seed_db)

    def _override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db

    try:
        yield {
            "engine": test_engine,
            "session_factory": TestingSessionLocal,
            "db_file": db_file,
            "data_dir": tmp_path,
        }
    finally:
        app.dependency_overrides.clear()
        test_engine.dispose()
        settings.data_dir = orig_data_dir
        settings.database_url = orig_db_url
        settings.backup_enabled = orig_backup_enabled
        settings.smtp_host = orig_smtp_host
        settings.login_max_attempts = orig_login_max
        settings.session_inactivity_minutes = orig_inactivity


@pytest.fixture()
def db_session(test_env: dict[str, Any]) -> Generator[Session, None, None]:
    """Sesión SQLAlchemy directa sobre la DB aislada del test."""
    SessionFactory = test_env["session_factory"]
    db = SessionFactory()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client(test_env: dict[str, Any]) -> Generator[TestClient, None, None]:
    """FastAPI TestClient conectado a la DB aislada del test."""
    tc = TestClient(app)
    yield tc
    tc.close()


@pytest.fixture()
def admin_login(client: TestClient) -> dict[str, Any]:
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": settings.seed_admin_email, "password": settings.seed_admin_password},
    )
    assert resp.status_code == 200, f"Seed admin login failed: {resp.text}"
    return resp.json()


@pytest.fixture()
def admin_headers(admin_login: dict[str, Any]) -> dict[str, str]:
    return {"Authorization": f"Bearer {admin_login['access_token']}"}


@pytest.fixture()
def operator_user(client: TestClient, admin_headers: dict[str, str]) -> dict[str, Any]:
    resp = client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "full_name": "Operador Reparto",
            "email": "operador@pension.local",
            "password": "Operador123!",
            "role": "operador",
        },
    )
    assert resp.status_code == 201, f"Operator creation failed: {resp.text}"
    data = resp.json()
    data["raw_password"] = "Operador123!"
    return data


@pytest.fixture()
def operator_headers(client: TestClient, operator_user: dict[str, Any]) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": operator_user["email"], "password": operator_user["raw_password"]},
    )
    assert resp.status_code == 200, f"Operator login failed: {resp.text}"
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.fixture()
def make_plan(client: TestClient, admin_headers: dict[str, str]) -> Callable[..., dict[str, Any]]:
    counter = {"n": 0}

    def _create(**overrides: Any) -> dict[str, Any]:
        counter["n"] += 1
        payload = {
            "name": f"Plan Almuerzo #{counter['n']}",
            "description": "Almuerzo casero completo",
            "price": 200.00,
            "duration_type": "mensual",
            "service_days": "lunes_a_viernes",
            "included_meals": "Solo almuerzo",
        }
        payload.update(overrides)
        resp = client.post("/api/v1/plans", headers=admin_headers, json=payload)
        assert resp.status_code == 201, f"make_plan failed: {resp.status_code} {resp.text}"
        return resp.json()

    return _create


@pytest.fixture()
def make_client(client: TestClient, admin_headers: dict[str, str]) -> Callable[..., dict[str, Any]]:
    counter = {"n": 0}

    def _create(**overrides: Any) -> dict[str, Any]:
        counter["n"] += 1
        idx = counter["n"]
        payload = {
            "full_name": f"Cliente Prueba {idx}",
            "dni": f"{10000000 + idx:08d}",
            "phone": f"{900000000 + idx:09d}",
            "address": f"Av. Arequipa {100 + idx}",
            "reference": "Frente al parque",
            "zone": "Miraflores",
            "route_order": idx,
            "email": f"cliente{idx}@ejemplo.com",
            "notes": "Sin ají",
        }
        payload.update(overrides)
        resp = client.post("/api/v1/clients", headers=admin_headers, json=payload)
        assert resp.status_code == 201, f"make_client failed: {resp.status_code} {resp.text}"
        return resp.json()

    return _create


@pytest.fixture()
def make_subscription(client: TestClient, admin_headers: dict[str, str]) -> Callable[..., dict[str, Any]]:
    def _create(
        client_id: int,
        plan_id: int,
        start_date: date | str,
        apply_credit: bool = True,
        notes: str = "",
    ) -> dict[str, Any]:
        sd = start_date.isoformat() if isinstance(start_date, date) else start_date
        resp = client.post(
            "/api/v1/subscriptions",
            headers=admin_headers,
            json={
                "client_id": client_id,
                "plan_id": plan_id,
                "start_date": sd,
                "apply_credit": apply_credit,
                "notes": notes,
            },
        )
        assert resp.status_code == 201, f"make_subscription failed: {resp.status_code} {resp.text}"
        return resp.json()

    return _create


@pytest.fixture()
def make_payment(client: TestClient, admin_headers: dict[str, str]) -> Callable[..., dict[str, Any]]:
    def _create(
        client_id: int,
        amount: float | str,
        method: str = "yape",
        subscription_id: int | None = None,
        payment_date: date | str | None = None,
        operation_number: str = "OP-1001",
        notes: str = "",
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "client_id": client_id,
            "amount": amount,
            "method": method,
            "operation_number": operation_number,
            "notes": notes,
        }
        if subscription_id is not None:
            payload["subscription_id"] = subscription_id
        if payment_date is not None:
            payload["payment_date"] = (
                payment_date.isoformat() if isinstance(payment_date, date) else payment_date
            )
        resp = client.post("/api/v1/payments", headers=admin_headers, json=payload)
        assert resp.status_code == 201, f"make_payment failed: {resp.status_code} {resp.text}"
        return resp.json()

    return _create


def next_weekday(from_date: date, weekday: int) -> date:
    """Retorna la fecha >= from_date con el día de semana indicado (0=Lun .. 6=Dom)."""
    delta = (weekday - from_date.weekday()) % 7
    return from_date + timedelta(days=delta)

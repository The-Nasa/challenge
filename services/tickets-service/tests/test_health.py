"""Unit tests for Kubernetes probes (/healthz, /readyz) and X-Request-ID middleware."""
from __future__ import annotations

import re

from fastapi.testclient import TestClient

from app.database import get_db
from app.main import create_app


def test_healthz_root_and_prefixed(client: TestClient) -> None:
    for path in ("/healthz", "/api/tickets/healthz"):
        resp = client.get(path, headers={"X-Request-ID": "req-health-001"})
        assert resp.status_code == 200
        assert resp.headers.get("X-Request-ID") == "req-health-001"
        body = resp.json()
        assert body["status"] == "ok"
        assert body["service"] == "tickets-service"
        assert body["timezone"] == "America/Lima"
        assert re.match(r"^\d{2}/\d{2}/\d{4} \d{2}:\d{2}:\d{2}$", body["server_time"])


def test_readyz_root_and_prefixed(client: TestClient) -> None:
    for path in ("/readyz", "/api/tickets/readyz"):
        resp = client.get(path)
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ready"
        assert body["service"] == "tickets-service"
        assert body["database"] == "connected"


def test_readyz_returns_503_when_db_unavailable() -> None:
    app = create_app()

    class BrokenSession:
        def execute(self, *_args, **_kwargs):
            raise RuntimeError("connection lost")

    app.dependency_overrides[get_db] = lambda: BrokenSession()
    with TestClient(app) as tc:
        resp = tc.get("/readyz")
        assert resp.status_code == 503
        assert resp.json()["database"] == "disconnected"

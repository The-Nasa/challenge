"""Tests for liveness/readiness probes and structured logging middleware."""
from __future__ import annotations

import re

from fastapi.testclient import TestClient

from app.database import get_db
from app.main import app


def test_healthz_root_and_prefixed(client: TestClient) -> None:
    for path in ("/healthz", "/api/events/healthz"):
        resp = client.get(path, headers={"X-Request-ID": "req-probe-01"})
        assert resp.status_code == 200
        assert resp.headers["X-Request-ID"] == "req-probe-01"
        body = resp.json()
        assert body["status"] == "ok"
        assert body["service"] == "events-service"
        assert body["version"] == "2.0.0"
        assert body["timezone"] == "America/Lima"
        assert re.match(r"^\d{2}/\d{2}/\d{4} \d{2}:\d{2}:\d{2}$", body["server_time"])


def test_readyz_root_and_prefixed(client: TestClient) -> None:
    for path in ("/readyz", "/api/events/readyz"):
        resp = client.get(path)
        assert resp.status_code == 200
        assert "X-Request-ID" in resp.headers
        assert resp.json() == {
            "status": "ready",
            "service": "events-service",
            "database": "connected",
        }


def test_readyz_returns_503_when_db_unavailable(client: TestClient) -> None:
    class BrokenSession:
        def execute(self, *_args, **_kwargs):
            raise RuntimeError("DB connection refused")

    previous = app.dependency_overrides[get_db]
    app.dependency_overrides[get_db] = lambda: BrokenSession()
    try:
        for path in ("/readyz", "/api/events/readyz"):
            resp = client.get(path)
            assert resp.status_code == 503
            assert resp.json() == {
                "status": "not_ready",
                "service": "events-service",
                "database": "disconnected",
            }
    finally:
        app.dependency_overrides[get_db] = previous

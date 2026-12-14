"""Unit tests for Kubernetes probes, prefixed health endpoints, and logging headers."""
from __future__ import annotations

import re

from fastapi.testclient import TestClient

from app.database import get_db

PERU_TIME_REGEX = re.compile(r"^\d{2}/\d{2}/\d{4} \d{2}:\d{2}:\d{2}$")


def test_healthz_root_and_prefixed(client: TestClient) -> None:
    for path in ("/healthz", "/api/auth/healthz"):
        res = client.get(path, headers={"X-Request-ID": "req-health-01"})
        assert res.status_code == 200
        assert res.headers["X-Request-ID"] == "req-health-01"
        body = res.json()
        assert body["status"] == "ok"
        assert body["service"] == "auth-service"
        assert body["timezone"] == "America/Lima"
        assert PERU_TIME_REGEX.match(body["server_time"])


def test_readyz_root_and_prefixed(client: TestClient) -> None:
    for path in ("/readyz", "/api/auth/readyz"):
        res = client.get(path)
        assert res.status_code == 200
        assert res.headers.get("X-Request-ID")
        body = res.json()
        assert body == {
            "status": "ready",
            "service": "auth-service",
            "database": "connected",
        }


def test_readyz_returns_503_when_db_unavailable(client: TestClient) -> None:
    class BrokenSession:
        def execute(self, *_args, **_kwargs):
            raise RuntimeError("DB down")

    client.app.dependency_overrides[get_db] = lambda: BrokenSession()
    res = client.get("/api/auth/readyz")
    assert res.status_code == 503
    assert res.json()["database"] == "disconnected"

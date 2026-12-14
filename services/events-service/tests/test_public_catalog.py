"""Tests for public catalog without login, filters, live availability, and share_path (RF-14)."""
from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import internal_headers, sample_event_payload


def test_public_catalog_filters_and_hides_non_public_events(
    client: TestClient,
    org1_headers: dict[str, str],
) -> None:
    ev_lima = client.post(
        "/api/events",
        json=sample_event_payload(
            title="Festival Rock Lima",
            category="concierto",
            city="Lima",
            venue="Arena 1",
            start_at="2026-12-20T20:00:00-05:00",
            end_at="2026-12-20T23:00:00-05:00",
            zones=[{"name": "General", "price": 90.0, "total_capacity": 5, "max_per_order": 5}],
        ),
        headers=org1_headers,
    ).json()

    ev_cusco = client.post(
        "/api/events",
        json=sample_event_payload(
            title="Cumbre Cloud Cusco",
            category="conferencia",
            city="Cusco",
            venue="Centro de Convenciones Cusco",
            start_at="2027-01-15T09:00:00-05:00",
            end_at="2027-01-15T18:00:00-05:00",
            zones=[{"name": "Entrada Full", "price": 150.0, "total_capacity": 2, "max_per_order": 2}],
        ),
        headers=org1_headers,
    ).json()

    # Draft event must NOT appear in catalog or public detail
    ev_draft = client.post(
        "/api/events",
        json=sample_event_payload(title="Evento Secreto", status="borrador", zones=[]),
        headers=org1_headers,
    ).json()

    # Cancelled event must NOT appear in catalog list
    ev_cancel = client.post(
        "/api/events",
        json=sample_event_payload(title="Evento Cancelado"),
        headers=org1_headers,
    ).json()
    assert client.patch(
        f"/api/events/{ev_cancel['id']}/status",
        json={"status": "cancelado"},
        headers=org1_headers,
    ).status_code == 200

    # Sell out ev_cusco -> still appears in public catalog with status agotado
    cusco_zone_id = ev_cusco["zones"][0]["id"]
    assert client.post(
        f"/api/events/internal/zones/{cusco_zone_id}/reserve",
        json={"quantity": 2, "order_id": 50},
        headers=internal_headers(),
    ).status_code == 200

    # Public list without auth returns publicado + agotado
    catalog = client.get("/api/events/public")
    assert catalog.status_code == 200
    items = catalog.json()
    assert [e["id"] for e in items] == [ev_lima["id"], ev_cusco["id"]]
    assert items[1]["status"] == "agotado"
    assert items[1]["available_capacity"] == 0

    # Search by title / venue / city
    assert len(client.get("/api/events/public", params={"search": "arena 1"}).json()) == 1
    assert len(client.get("/api/events/public", params={"search": "cusco"}).json()) == 1
    assert len(client.get("/api/events/public", params={"city": "Lima"}).json()) == 1
    assert len(client.get("/api/events/public", params={"category": "conferencia"}).json()) == 1

    # Date range filters
    dec_only = client.get(
        "/api/events/public",
        params={"date_from": "2026-12-01", "date_to": "2026-12-31"},
    ).json()
    assert [e["id"] for e in dec_only] == [ev_lima["id"]]

    jan_only = client.get(
        "/api/events/public",
        params={"date_from": "2027-01-01", "date_to": "2027-01-31"},
    ).json()
    assert [e["id"] for e in jan_only] == [ev_cusco["id"]]

    # Public detail with share_path (NO WhatsApp)
    detail = client.get(f"/api/events/public/{ev_lima['id']}")
    assert detail.status_code == 200
    body = detail.json()
    assert body["share_path"] == f"/eventos/{ev_lima['id']}"
    assert "whatsapp" not in str(body).lower()

    # Draft hidden with 404
    assert client.get(f"/api/events/public/{ev_draft['id']}").status_code == 404
    assert client.get("/api/events/public/999999").status_code == 404

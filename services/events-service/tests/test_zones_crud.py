"""Tests for zone CRUD, RF-10 constraints, RF-12 price edits, and capacity-driven status sync."""
from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import internal_headers, sample_event_payload


def test_zone_create_duplicate_and_validation_rf10(
    client: TestClient,
    org1_headers: dict[str, str],
    org2_headers: dict[str, str],
) -> None:
    ev = client.post("/api/events", json=sample_event_payload(), headers=org1_headers).json()
    event_id = ev["id"]

    # Add new zone
    created = client.post(
        f"/api/events/{event_id}/zones",
        json={"name": "Preferencial", "price": 175.75, "total_capacity": 50, "max_per_order": 5},
        headers=org1_headers,
    )
    assert created.status_code == 201
    zone = created.json()
    assert zone["name"] == "Preferencial"
    assert zone["price"] == 175.75
    assert zone["available_capacity"] == 50

    # Duplicate zone name (case-insensitive) -> 409
    dup = client.post(
        f"/api/events/{event_id}/zones",
        json={"name": "preferencial", "price": 180.0, "total_capacity": 10, "max_per_order": 2},
        headers=org1_headers,
    )
    assert dup.status_code == 409

    # max_per_order > total_capacity -> 422
    invalid = client.post(
        f"/api/events/{event_id}/zones",
        json={"name": "Box", "price": 500.0, "total_capacity": 3, "max_per_order": 5},
        headers=org1_headers,
    )
    assert invalid.status_code == 422

    # Another organizer cannot add/update/delete zones -> 403
    assert client.post(
        f"/api/events/{event_id}/zones",
        json={"name": "Intruso", "price": 10.0, "total_capacity": 10, "max_per_order": 2},
        headers=org2_headers,
    ).status_code == 403


def test_zone_price_update_rf12_and_capacity_floor_and_agotado_recovery(
    client: TestClient,
    org1_headers: dict[str, str],
) -> None:
    ev = client.post(
        "/api/events",
        json=sample_event_payload(
            zones=[{"name": "VIP", "price": 200.00, "total_capacity": 4, "max_per_order": 4}]
        ),
        headers=org1_headers,
    ).json()
    event_id = ev["id"]
    zone_id = ev["zones"][0]["id"]

    # Reserve and sell all 4 -> event becomes agotado
    res = client.post(
        f"/api/events/internal/zones/{zone_id}/reserve",
        json={"quantity": 4, "order_id": 1},
        headers=internal_headers(),
    )
    assert res.status_code == 200
    assert res.json()["event_status"] == "agotado"

    assert client.post(
        f"/api/events/internal/zones/{zone_id}/confirm-sale",
        json={"quantity": 4, "order_id": 1},
        headers=internal_headers(),
    ).status_code == 200

    # Reducing total_capacity below sold_capacity (4) -> 409
    shrink = client.put(
        f"/api/events/{event_id}/zones/{zone_id}",
        json={"total_capacity": 3},
        headers=org1_headers,
    )
    assert shrink.status_code == 409

    # RF-12: updating price & expanding capacity works and auto-recovers agotado -> publicado
    upd = client.put(
        f"/api/events/{event_id}/zones/{zone_id}",
        json={"price": 249.90, "total_capacity": 6},
        headers=org1_headers,
    )
    assert upd.status_code == 200
    body = upd.json()
    assert body["price"] == 249.9
    assert body["sold_capacity"] == 4
    assert body["available_capacity"] == 2

    ev_after = client.get(f"/api/events/{event_id}", headers=org1_headers).json()
    assert ev_after["status"] == "publicado"

    # Deleting zone with sold tickets -> 409
    assert client.delete(f"/api/events/{event_id}/zones/{zone_id}", headers=org1_headers).status_code == 409


def test_zone_delete_when_empty(
    client: TestClient,
    org1_headers: dict[str, str],
) -> None:
    ev = client.post("/api/events", json=sample_event_payload(), headers=org1_headers).json()
    event_id = ev["id"]
    zone_id = ev["zones"][1]["id"]

    del_resp = client.delete(f"/api/events/{event_id}/zones/{zone_id}", headers=org1_headers)
    assert del_resp.status_code == 200
    refreshed = client.get(f"/api/events/{event_id}", headers=org1_headers).json()
    assert len(refreshed["zones"]) == 1

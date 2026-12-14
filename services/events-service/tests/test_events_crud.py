"""Tests for event CRUD, RBAC ownership, RF-09, RF-11 state machine, and RF-13 delete protection."""
from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import FakeAuthClient, internal_headers, sample_event_payload


def test_create_event_as_organizer_forces_ownership_and_emits_audit(
    client: TestClient,
    org1_headers: dict[str, str],
    fake_auth_client: FakeAuthClient,
) -> None:
    payload = sample_event_payload(organizer_id=999)
    resp = client.post("/api/events", json=payload, headers=org1_headers)
    assert resp.status_code == 201
    data = resp.json()
    assert data["organizer_id"] == 2
    assert data["organizer_name"] == "Org Uno"
    assert data["status"] == "publicado"
    assert data["share_path"] == f"/eventos/{data['id']}"
    assert data["total_capacity"] == 30
    assert data["available_capacity"] == 30
    assert data["min_price"] == 100.0
    assert len(data["zones"]) == 2
    assert any(a.action == "EVENT_CREATED" and a.entity_id == str(data["id"]) for a in fake_auth_client.audit_logs)


def test_admin_can_assign_specific_organizer_id(
    client: TestClient,
    admin_headers: dict[str, str],
) -> None:
    payload = sample_event_payload(organizer_id=3)
    resp = client.post("/api/events", json=payload, headers=admin_headers)
    assert resp.status_code == 201
    data = resp.json()
    assert data["organizer_id"] == 3
    assert data["organizer_name"] == "Org Dos"


def test_create_event_rejects_invalid_dates_and_empty_published_zones(
    client: TestClient,
    org1_headers: dict[str, str],
) -> None:
    bad_dates = sample_event_payload(
        start_at="2026-12-20T22:00:00-05:00",
        end_at="2026-12-20T20:00:00-05:00",
    )
    assert client.post("/api/events", json=bad_dates, headers=org1_headers).status_code == 422

    published_no_zones = sample_event_payload(status="publicado", zones=[])
    resp = client.post("/api/events", json=published_no_zones, headers=org1_headers)
    assert resp.status_code == 400


def test_rbac_blocks_validator_and_buyer_from_event_mutations_and_cross_organizer_access(
    client: TestClient,
    admin_headers: dict[str, str],
    org1_headers: dict[str, str],
    org2_headers: dict[str, str],
    validator_headers: dict[str, str],
    buyer_headers: dict[str, str],
) -> None:
    assert client.post("/api/events", json=sample_event_payload(), headers=validator_headers).status_code == 403
    assert client.post("/api/events", json=sample_event_payload(), headers=buyer_headers).status_code == 403
    assert client.get("/api/events", headers=buyer_headers).status_code == 403

    created = client.post("/api/events", json=sample_event_payload(), headers=org1_headers).json()
    event_id = created["id"]

    # Org 2 cannot view, edit, change status, or delete Org 1's event
    assert client.get(f"/api/events/{event_id}", headers=org2_headers).status_code == 403
    assert client.put(f"/api/events/{event_id}", json={"title": "Hijacked"}, headers=org2_headers).status_code == 403
    assert client.patch(f"/api/events/{event_id}/status", json={"status": "cancelado"}, headers=org2_headers).status_code == 403
    assert client.delete(f"/api/events/{event_id}", headers=org2_headers).status_code == 403

    # List visibility by role
    draft = client.post(
        "/api/events",
        json=sample_event_payload(title="Borrador Org 2", status="borrador", zones=[]),
        headers=org2_headers,
    ).json()

    admin_list = client.get("/api/events", headers=admin_headers).json()
    assert len(admin_list) == 2

    org1_list = client.get("/api/events", headers=org1_headers).json()
    assert [e["id"] for e in org1_list] == [event_id]

    validator_list = client.get("/api/events", headers=validator_headers).json()
    assert [e["id"] for e in validator_list] == [event_id]
    assert client.get(f"/api/events/{event_id}", headers=validator_headers).status_code == 200
    assert client.get(f"/api/events/{draft['id']}", headers=validator_headers).status_code == 403

    # Admin can update Org 1's event
    upd = client.put(f"/api/events/{event_id}", json={"title": "Título Actualizado Admin"}, headers=admin_headers)
    assert upd.status_code == 200
    assert upd.json()["title"] == "Título Actualizado Admin"


def test_event_status_state_machine_rf11(
    client: TestClient,
    org1_headers: dict[str, str],
) -> None:
    draft = client.post(
        "/api/events",
        json=sample_event_payload(status="borrador", zones=[]),
        headers=org1_headers,
    ).json()
    event_id = draft["id"]

    # Cannot publish without zones
    assert client.patch(
        f"/api/events/{event_id}/status",
        json={"status": "publicado"},
        headers=org1_headers,
    ).status_code == 400

    # Cannot jump borrador -> finalizado
    assert client.patch(
        f"/api/events/{event_id}/status",
        json={"status": "finalizado"},
        headers=org1_headers,
    ).status_code == 409

    # Add a zone, then publish
    zone_resp = client.post(
        f"/api/events/{event_id}/zones",
        json={"name": "Platea", "price": 80.0, "total_capacity": 10, "max_per_order": 5},
        headers=org1_headers,
    )
    assert zone_resp.status_code == 201
    zone_id = zone_resp.json()["id"]

    pub = client.patch(
        f"/api/events/{event_id}/status",
        json={"status": "publicado"},
        headers=org1_headers,
    )
    assert pub.status_code == 200
    assert pub.json()["status"] == "publicado"

    # Can revert publicado -> borrador while sold+reserved == 0
    back_to_draft = client.patch(
        f"/api/events/{event_id}/status",
        json={"status": "borrador"},
        headers=org1_headers,
    )
    assert back_to_draft.status_code == 200
    assert back_to_draft.json()["status"] == "borrador"

    # Publish again, reserve 1 ticket -> cannot revert to borrador
    assert client.patch(
        f"/api/events/{event_id}/status",
        json={"status": "publicado"},
        headers=org1_headers,
    ).status_code == 200
    assert client.post(
        f"/api/events/internal/zones/{zone_id}/reserve",
        json={"quantity": 1, "order_id": 10},
        headers=internal_headers(),
    ).status_code == 200

    assert client.patch(
        f"/api/events/{event_id}/status",
        json={"status": "borrador"},
        headers=org1_headers,
    ).status_code == 409

    # Finalize -> terminal state cannot transition or edit
    fin = client.patch(
        f"/api/events/{event_id}/status",
        json={"status": "finalizado"},
        headers=org1_headers,
    )
    assert fin.status_code == 200
    assert fin.json()["status"] == "finalizado"

    assert client.patch(
        f"/api/events/{event_id}/status",
        json={"status": "cancelado"},
        headers=org1_headers,
    ).status_code == 409
    assert client.put(
        f"/api/events/{event_id}",
        json={"title": "Intento en finalizado"},
        headers=org1_headers,
    ).status_code == 409


def test_delete_event_protection_rf13(
    client: TestClient,
    org1_headers: dict[str, str],
) -> None:
    # Event without sales/reservations can be deleted
    clean_ev = client.post("/api/events", json=sample_event_payload(), headers=org1_headers).json()
    del_ok = client.delete(f"/api/events/{clean_ev['id']}", headers=org1_headers)
    assert del_ok.status_code == 200
    assert client.get(f"/api/events/{clean_ev['id']}", headers=org1_headers).status_code == 404

    # Event with reserved tickets cannot be deleted (409)
    active_ev = client.post("/api/events", json=sample_event_payload(), headers=org1_headers).json()
    zone_id = active_ev["zones"][0]["id"]
    assert client.post(
        f"/api/events/internal/zones/{zone_id}/reserve",
        json={"quantity": 2, "order_id": 101},
        headers=internal_headers(),
    ).status_code == 200

    del_reserved = client.delete(f"/api/events/{active_ev['id']}", headers=org1_headers)
    assert del_reserved.status_code == 409

    # Confirm sale -> still cannot be deleted (409)
    assert client.post(
        f"/api/events/internal/zones/{zone_id}/confirm-sale",
        json={"quantity": 2, "order_id": 101},
        headers=internal_headers(),
    ).status_code == 200
    del_sold = client.delete(f"/api/events/{active_ev['id']}", headers=org1_headers)
    assert del_sold.status_code == 409

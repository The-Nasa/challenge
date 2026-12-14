"""Tests for atomic capacity control (BR-01), auto agotado<->publicado sync, and internal KPIs."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.database import Base, build_engine
from app.models import Event, Zone
from app.schemas import CapacityActionRequest
from app.services import capacity_service
from app.utils.time_utils import now_lima
from tests.conftest import FakeAuthClient, internal_headers, sample_event_payload


def test_atomic_reserve_oversell_rejection_confirm_and_release_lifecycle(
    client: TestClient,
    org1_headers: dict[str, str],
    fake_auth_client: FakeAuthClient,
) -> None:
    ev = client.post(
        "/api/events",
        json=sample_event_payload(
            zones=[
                {"name": "VIP", "price": 150.00, "total_capacity": 5, "max_per_order": 3},
                {"name": "General", "price": 80.00, "total_capacity": 2, "max_per_order": 2},
            ]
        ),
        headers=org1_headers,
    ).json()
    event_id = ev["id"]
    vip_id = ev["zones"][0]["id"]
    gen_id = ev["zones"][1]["id"]

    # Internal zone snapshot
    snap = client.get(f"/api/events/internal/zones/{vip_id}", headers=internal_headers())
    assert snap.status_code == 200
    snap_data = snap.json()
    assert snap_data["event_id"] == event_id
    assert snap_data["zone_name"] == "VIP"
    assert snap_data["unit_price"] == 150.0
    assert snap_data["available_capacity"] == 5

    # Exceeds max_per_order -> 400
    over_limit = client.post(
        f"/api/events/internal/zones/{vip_id}/reserve",
        json={"quantity": 4, "order_id": 1},
        headers=internal_headers(),
    )
    assert over_limit.status_code == 400

    # Reserve 3 in VIP -> 2 left, event still publicado
    r1 = client.post(
        f"/api/events/internal/zones/{vip_id}/reserve",
        json={"quantity": 3, "order_id": 1},
        headers=internal_headers(),
    )
    assert r1.status_code == 200
    assert r1.json()["available_capacity"] == 2
    assert r1.json()["event_status"] == "publicado"

    # Attempt oversell of 3 when only 2 remain -> 409 Conflict (BR-01)
    r_oversell = client.post(
        f"/api/events/internal/zones/{vip_id}/reserve",
        json={"quantity": 3, "order_id": 2},
        headers=internal_headers(),
    )
    assert r_oversell.status_code == 409

    # Reserve remaining 2 in VIP -> VIP is full, General still has 2 -> still publicado
    r2 = client.post(
        f"/api/events/internal/zones/{vip_id}/reserve",
        json={"quantity": 2, "order_id": 2},
        headers=internal_headers(),
    )
    assert r2.status_code == 200
    assert r2.json()["available_capacity"] == 0
    assert r2.json()["event_status"] == "publicado"

    # Reserve all 2 in General -> total available == 0 -> auto transition to agotado!
    r3 = client.post(
        f"/api/events/internal/zones/{gen_id}/reserve",
        json={"quantity": 2, "order_id": 3},
        headers=internal_headers(),
    )
    assert r3.status_code == 200
    assert r3.json()["available_capacity"] == 0
    assert r3.json()["event_status"] == "agotado"
    assert any(a.action == "EVENT_SOLD_OUT" for a in fake_auth_client.audit_logs)

    # Attempting to reserve while agotado -> 409
    assert client.post(
        f"/api/events/internal/zones/{gen_id}/reserve",
        json={"quantity": 1, "order_id": 4},
        headers=internal_headers(),
    ).status_code == 409

    # Confirm sale of 3 VIP seats
    c1 = client.post(
        f"/api/events/internal/zones/{vip_id}/confirm-sale",
        json={"quantity": 3, "order_id": 1},
        headers=internal_headers(),
    )
    assert c1.status_code == 200
    assert c1.json()["available_capacity"] == 0

    # Confirming more than reserved (only 2 reserved left) -> 409
    assert client.post(
        f"/api/events/internal/zones/{vip_id}/confirm-sale",
        json={"quantity": 3, "order_id": 99},
        headers=internal_headers(),
    ).status_code == 409

    # Release 2 reserved seats on expiration -> restores event from agotado -> publicado!
    rel_exp = client.post(
        f"/api/events/internal/zones/{vip_id}/release",
        json={"quantity": 2, "order_id": 2, "source": "reservation_expired"},
        headers=internal_headers(),
    )
    assert rel_exp.status_code == 200
    rel_data = rel_exp.json()
    assert rel_data["released"] is True
    assert rel_data["available_capacity"] == 2
    assert rel_data["event_status"] == "publicado"
    assert rel_data["reason"] == "reservation_expired"

    # Release 1 sold seat via refund while event is NOT finalizado -> returns capacity
    rel_ref = client.post(
        f"/api/events/internal/zones/{vip_id}/release",
        json={"quantity": 1, "order_id": 1, "source": "refund"},
        headers=internal_headers(),
    )
    assert rel_ref.status_code == 200
    assert rel_ref.json()["released"] is True
    assert rel_ref.json()["available_capacity"] == 3

    # Finalize event -> refund must NOT release capacity (RF-26)
    assert client.patch(
        f"/api/events/{event_id}/status",
        json={"status": "finalizado"},
        headers=org1_headers,
    ).status_code == 200

    rel_finished = client.post(
        f"/api/events/internal/zones/{vip_id}/release",
        json={"quantity": 2, "order_id": 1, "source": "refund"},
        headers=internal_headers(),
    )
    assert rel_finished.status_code == 200
    fin_data = rel_finished.json()
    assert fin_data["released"] is False
    assert fin_data["reason"] == "event_finished"
    assert fin_data["available_capacity"] == 3
    assert fin_data["event_status"] == "finalizado"


def test_concurrent_reservations_guarantee_zero_overselling(tmp_path: Path) -> None:
    """Stress-test BR-01 with 12 concurrent threads competing for 5 seats."""
    db_file = tmp_path / "concurrent_events.db"
    eng = build_engine(f"sqlite:///{db_file}")
    Base.metadata.create_all(bind=eng)
    SessionFactory = sessionmaker(bind=eng, autoflush=False, autocommit=False, expire_on_commit=False)

    now = now_lima()
    with SessionFactory() as db:
        ev = Event(
            title="Concurrencia Test",
            description="Prueba atómica de concurrencia",
            category="concierto",
            start_at=now,
            end_at=now,
            venue="Estadio",
            address="Av. Lima 123",
            city="Lima",
            organizer_id=2,
            organizer_name="Org Uno",
            status="publicado",
            created_at=now,
            updated_at=now,
        )
        zone = Zone(
            name="VIP",
            price=100,
            total_capacity=5,
            sold_capacity=0,
            reserved_capacity=0,
            max_per_order=2,
            created_at=now,
            updated_at=now,
        )
        ev.zones.append(zone)
        db.add(ev)
        db.commit()
        zone_id = zone.id
        event_id = ev.id

    fake_auth = FakeAuthClient()

    def _try_reserve(idx: int) -> bool:
        with SessionFactory() as thread_db:
            try:
                capacity_service.reserve_zone_capacity(
                    thread_db,
                    zone_id,
                    CapacityActionRequest(quantity=1, order_id=idx),
                    fake_auth,
                )
                return True
            except Exception:
                return False

    with ThreadPoolExecutor(max_workers=12) as pool:
        outcomes = list(pool.map(_try_reserve, range(12)))

    assert sum(outcomes) == 5
    with SessionFactory() as verify_db:
        z = verify_db.get(Zone, zone_id)
        e = verify_db.get(Event, event_id)
        assert z is not None and e is not None
        assert z.reserved_capacity == 5
        assert z.available_capacity == 0
        assert e.status == "agotado"

    eng.dispose()


def test_internal_event_and_summary_kpis(
    client: TestClient,
    org1_headers: dict[str, str],
    org2_headers: dict[str, str],
) -> None:
    ev1 = client.post(
        "/api/events",
        json=sample_event_payload(
            zones=[{"name": "General", "price": 100.0, "total_capacity": 10, "max_per_order": 5}]
        ),
        headers=org1_headers,
    ).json()
    z1 = ev1["zones"][0]["id"]

    # Reserve and confirm 5 of 10 -> 50% occupancy
    assert client.post(
        f"/api/events/internal/zones/{z1}/reserve",
        json={"quantity": 5, "order_id": 1},
        headers=internal_headers(),
    ).status_code == 200
    assert client.post(
        f"/api/events/internal/zones/{z1}/confirm-sale",
        json={"quantity": 5, "order_id": 1},
        headers=internal_headers(),
    ).status_code == 200

    # Org 2 has 1 draft event (excluded from active/capacity KPIs)
    client.post(
        "/api/events",
        json=sample_event_payload(title="Draft Org2", status="borrador", zones=[]),
        headers=org2_headers,
    )

    internal_ev = client.get(f"/api/events/internal/events/{ev1['id']}", headers=internal_headers())
    assert internal_ev.status_code == 200
    assert internal_ev.json()["sold_capacity"] == 5

    summary = client.get("/api/events/internal/summary", headers=internal_headers()).json()
    assert summary["total_events"] == 2
    assert summary["active_events_count"] == 1
    assert summary["draft_events_count"] == 1
    assert summary["total_capacity"] == 10
    assert summary["sold_capacity"] == 5
    assert summary["average_occupancy_pct"] == 50.0

    # Scoped to org2
    org2_summary = client.get(
        "/api/events/internal/summary",
        params={"organizer_id": 3},
        headers=internal_headers(),
    ).json()
    assert org2_summary["total_events"] == 1
    assert org2_summary["active_events_count"] == 0
    assert org2_summary["average_occupancy_pct"] == 0.0

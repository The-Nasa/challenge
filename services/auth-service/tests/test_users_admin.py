"""Unit tests for RF-04 (RBAC) and RF-05 (admin user management CRUD)."""
from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import register_buyer


def test_users_endpoints_enforce_admin_rbac_rf04(
    client: TestClient,
    admin_headers: dict[str, str],
) -> None:
    buyer = register_buyer(client, dni="78111111", phone="981111111", email="buyer1@example.com")
    buyer_headers = {"Authorization": f"Bearer {buyer['access_token']}"}

    # Unauthenticated -> 401
    assert client.get("/api/auth/users").status_code == 401

    # Comprador -> 403
    assert client.get("/api/auth/users", headers=buyer_headers).status_code == 403
    assert client.get(f"/api/auth/users/{buyer['user']['id']}", headers=buyer_headers).status_code == 403
    assert client.patch(
        f"/api/auth/users/{buyer['user']['id']}",
        json={"full_name": "Hack"},
        headers=buyer_headers,
    ).status_code == 403
    assert client.post(
        f"/api/auth/users/{buyer['user']['id']}/unlock",
        headers=buyer_headers,
    ).status_code == 403

    # Organizador & validador -> 403
    for idx, role in enumerate(("organizador", "validador"), start=2):
        created = client.post(
            "/api/auth/users",
            json={
                "full_name": f"Usuario {role}",
                "dni": f"7811111{idx}",
                "phone": f"98111111{idx}",
                "email": f"{role}@example.com",
                "password": "Password123",
                "role": role,
            },
            headers=admin_headers,
        )
        assert created.status_code == 201
        login_res = client.post(
            "/api/auth/login",
            json={"email": f"{role}@example.com", "password": "Password123"},
        )
        assert login_res.status_code == 200
        role_headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}
        assert client.get("/api/auth/users", headers=role_headers).status_code == 403
        assert client.get("/api/auth/audit-logs", headers=role_headers).status_code == 403


def test_admin_crud_users_and_filters_rf05(
    client: TestClient,
    admin_auth: dict,
    admin_headers: dict[str, str],
) -> None:
    # Create organizer
    create_res = client.post(
        "/api/auth/users",
        json={
            "full_name": "Carlos Organizador",
            "dni": "78222222",
            "phone": "982222222",
            "email": "carlos@ticketwave.pe",
            "password": "OrgPassword1",
            "role": "organizador",
            "is_active": True,
        },
        headers=admin_headers,
    )
    assert create_res.status_code == 201
    created_id = create_res.json()["id"]
    assert create_res.json()["role"] == "organizador"

    # Duplicate check returns 409
    dup = client.post(
        "/api/auth/users",
        json={
            "full_name": "Duplicado",
            "dni": "78222222",
            "phone": "982222229",
            "email": "dup@ticketwave.pe",
            "password": "OrgPassword1",
            "role": "validador",
        },
        headers=admin_headers,
    )
    assert dup.status_code == 409

    # Get by ID & 404
    get_res = client.get(f"/api/auth/users/{created_id}", headers=admin_headers)
    assert get_res.status_code == 200
    assert get_res.json()["email"] == "carlos@ticketwave.pe"
    assert client.get("/api/auth/users/999999", headers=admin_headers).status_code == 404

    # List filters: role, is_active, search
    by_role = client.get("/api/auth/users?role=organizador", headers=admin_headers)
    assert by_role.status_code == 200
    assert len(by_role.json()) == 1
    assert by_role.json()[0]["id"] == created_id

    by_search = client.get("/api/auth/users?search=78222222", headers=admin_headers)
    assert by_search.status_code == 200
    assert len(by_search.json()) == 1

    # Patch role and profile
    patch_res = client.patch(
        f"/api/auth/users/{created_id}",
        json={"full_name": "Carlos Editado", "role": "validador"},
        headers=admin_headers,
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["full_name"] == "Carlos Editado"
    assert patch_res.json()["role"] == "validador"

    # Admin cannot deactivate themselves -> 400
    admin_id = admin_auth["user"]["id"]
    self_deact = client.patch(
        f"/api/auth/users/{admin_id}",
        json={"is_active": False},
        headers=admin_headers,
    )
    assert self_deact.status_code == 400
    assert self_deact.json()["code"] == "SELF_DEACTIVATION_FORBIDDEN"

    # Unlock nonexistent user -> 404
    assert client.post("/api/auth/users/999999/unlock", headers=admin_headers).status_code == 404

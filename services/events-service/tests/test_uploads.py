"""Tests for secure cover image uploads (PNG/JPEG/WEBP magic bytes, 5MB limit, path traversal)."""
from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import sample_event_payload

VALID_PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
VALID_JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64
VALID_WEBP = b"RIFF\x24\x00\x00\x00WEBP" + b"\x00" * 32


def test_cover_upload_valid_png_jpeg_webp_and_media_serving(
    client: TestClient,
    org1_headers: dict[str, str],
) -> None:
    ev = client.post("/api/events", json=sample_event_payload(), headers=org1_headers).json()
    event_id = ev["id"]

    cases = [
        ("poster.png", VALID_PNG, "image/png", ".png"),
        ("poster.jpg", VALID_JPEG, "image/jpeg", ".jpg"),
        ("poster.webp", VALID_WEBP, "image/webp", ".webp"),
    ]
    for filename, payload, expected_mime, expected_ext in cases:
        resp = client.post(
            f"/api/events/{event_id}/cover",
            files={"file": (filename, payload, "application/octet-stream")},
            headers=org1_headers,
        )
        assert resp.status_code == 200
        cover_url = resp.json()["cover_image_url"]
        assert cover_url.startswith("/api/events/media/")
        assert cover_url.endswith(expected_ext)

        # Public retrieval without login
        media_resp = client.get(cover_url)
        assert media_resp.status_code == 200
        assert media_resp.headers["content-type"].startswith(expected_mime)
        assert media_resp.content == payload


def test_cover_upload_rejects_bad_magic_bytes_empty_oversize_and_traversal(
    client: TestClient,
    org1_headers: dict[str, str],
    org2_headers: dict[str, str],
) -> None:
    ev = client.post("/api/events", json=sample_event_payload(), headers=org1_headers).json()
    event_id = ev["id"]

    # Fake PNG containing HTML/script
    fake_png = client.post(
        f"/api/events/{event_id}/cover",
        files={"file": ("evil.png", b"<html><script>alert(1)</script></html>", "image/png")},
        headers=org1_headers,
    )
    assert fake_png.status_code == 400

    # Empty file
    empty = client.post(
        f"/api/events/{event_id}/cover",
        files={"file": ("empty.png", b"", "image/png")},
        headers=org1_headers,
    )
    assert empty.status_code == 400

    # Oversize > 5 MB
    oversize = client.post(
        f"/api/events/{event_id}/cover",
        files={"file": ("huge.png", VALID_PNG + (b"\x00" * (5 * 1024 * 1024)), "image/png")},
        headers=org1_headers,
    )
    assert oversize.status_code == 400

    # Another organizer cannot upload cover
    forbidden = client.post(
        f"/api/events/{event_id}/cover",
        files={"file": ("poster.png", VALID_PNG, "image/png")},
        headers=org2_headers,
    )
    assert forbidden.status_code == 403

    # Path traversal and invalid media filenames return 404
    assert client.get("/api/events/media/..%2F..%2Fetc%2Fpasswd").status_code == 404
    assert client.get("/api/events/media/not-a-valid-uuid.png").status_code == 404

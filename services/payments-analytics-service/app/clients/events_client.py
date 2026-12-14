"""HTTP client for aggregated events and occupancy KPI summary."""
from __future__ import annotations

from typing import Any, Optional

import httpx

from app.config import HTTP_CONNECT_TIMEOUT_SECONDS, HTTP_READ_TIMEOUT_SECONDS, settings
from app.logging_utils import get_request_id, log_json


class EventsClient:
    """Thin httpx gateway reading /api/events/internal/summary with safe degradation."""

    def __init__(self, base_url: str | None = None, internal_token: str | None = None) -> None:
        self.base_url = (base_url or settings.events_service_url).rstrip("/")
        self.internal_token = internal_token or settings.internal_service_token
        self.timeout = httpx.Timeout(
            connect=HTTP_CONNECT_TIMEOUT_SECONDS,
            read=HTTP_READ_TIMEOUT_SECONDS,
            write=HTTP_READ_TIMEOUT_SECONDS,
            pool=HTTP_CONNECT_TIMEOUT_SECONDS,
        )

    def _headers(self) -> dict[str, str]:
        return {
            "X-Internal-Token": self.internal_token,
            "X-Request-ID": get_request_id(),
        }

    def get_summary(self, *, organizer_id: Optional[int] = None) -> dict[str, Any]:
        url = f"{self.base_url}/api/events/internal/summary"
        params: dict[str, Any] = {}
        if organizer_id is not None:
            params["organizer_id"] = organizer_id

        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.get(url, params=params, headers=self._headers())
            if response.status_code == 200:
                data = response.json()
                if isinstance(data, dict):
                    return data
            log_json("WARNING", "events_summary_unexpected_status", status_code=response.status_code)
        except httpx.HTTPError as exc:
            log_json("WARNING", "events_summary_transport_error", error=str(exc))

        return {
            "active_events_count": 0,
            "average_occupancy_pct": 0.0,
        }

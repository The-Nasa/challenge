"""HTTP client for order lookup, payment confirmation, refund, and attendance reports."""
from __future__ import annotations

from datetime import date
from typing import Any, Optional

import httpx

from app.config import HTTP_CONNECT_TIMEOUT_SECONDS, HTTP_READ_TIMEOUT_SECONDS, settings
from app.exceptions import ConflictError, NotFoundError, UpstreamServiceError
from app.logging_utils import get_request_id, log_json


class TicketsClient:
    """Thin httpx gateway communicating over internal REST with X-Internal-Token."""

    def __init__(self, base_url: str | None = None, internal_token: str | None = None) -> None:
        self.base_url = (base_url or settings.tickets_service_url).rstrip("/")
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

    def get_order(self, order_id: int) -> dict[str, Any]:
        url = f"{self.base_url}/api/tickets/internal/orders/{order_id}"
        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.get(url, headers=self._headers())
        except httpx.HTTPError as exc:
            log_json("ERROR", "tickets_get_order_error", order_id=order_id, error=str(exc))
            raise UpstreamServiceError("No se pudo consultar la orden en el servicio de tickets") from exc

        if response.status_code == 404:
            raise NotFoundError("La orden indicada no existe")
        if response.status_code >= 400:
            detail = _extract_detail(response, "Error al consultar la orden")
            raise UpstreamServiceError(detail, status_code=response.status_code)
        return response.json()

    def confirm_payment(
        self,
        order_id: int,
        *,
        payment_id: int,
        paid_amount: float,
        coupon_code: Optional[str],
        discount_amount: float,
    ) -> dict[str, Any]:
        url = f"{self.base_url}/api/tickets/internal/orders/{order_id}/confirm-payment"
        payload = {
            "payment_id": payment_id,
            "paid_amount": paid_amount,
            "coupon_code": coupon_code,
            "discount_amount": discount_amount,
        }
        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.post(url, json=payload, headers=self._headers())
        except httpx.HTTPError as exc:
            log_json("ERROR", "tickets_confirm_payment_error", order_id=order_id, error=str(exc))
            raise UpstreamServiceError("No se pudo confirmar la emisión de entradas") from exc

        if response.status_code == 409:
            raise ConflictError(_extract_detail(response, "La orden expiró o ya no puede pagarse"))
        if response.status_code == 404:
            raise NotFoundError("La orden indicada no existe")
        if response.status_code >= 400:
            detail = _extract_detail(response, "Error al emitir tickets para la orden")
            raise ConflictError(detail)
        return response.json()

    def refund_order(
        self,
        order_id: int,
        *,
        reason: str,
        refunded_by_user_id: int,
    ) -> dict[str, Any]:
        url = f"{self.base_url}/api/tickets/internal/orders/{order_id}/refund"
        payload = {
            "reason": reason,
            "refunded_by_user_id": refunded_by_user_id,
        }
        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.post(url, json=payload, headers=self._headers())
        except httpx.HTTPError as exc:
            log_json("ERROR", "tickets_refund_error", order_id=order_id, error=str(exc))
            raise UpstreamServiceError("No se pudo procesar el reembolso de entradas") from exc

        if response.status_code == 409:
            raise ConflictError(_extract_detail(response, "La orden ya fue reembolsada o no admite reembolso"))
        if response.status_code == 404:
            raise NotFoundError("La orden asociada al pago no existe")
        if response.status_code >= 400:
            raise UpstreamServiceError(
                _extract_detail(response, "Error al invalidar tickets de la orden"),
                status_code=502,
            )
        return response.json()

    def get_attendance_report(
        self,
        *,
        event_id: Optional[int] = None,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        organizer_id: Optional[int] = None,
    ) -> list[dict[str, Any]]:
        url = f"{self.base_url}/api/tickets/internal/attendance-report"
        params: dict[str, Any] = {}
        if event_id is not None:
            params["event_id"] = event_id
        if date_from is not None:
            params["date_from"] = date_from.isoformat()
        if date_to is not None:
            params["date_to"] = date_to.isoformat()
        if organizer_id is not None:
            params["organizer_id"] = organizer_id

        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.get(url, params=params, headers=self._headers())
        except httpx.HTTPError as exc:
            log_json("WARNING", "tickets_attendance_report_error", error=str(exc))
            return []

        if response.status_code >= 400:
            log_json("WARNING", "tickets_attendance_report_status", status_code=response.status_code)
            return []

        body = response.json()
        if isinstance(body, list):
            return body
        if isinstance(body, dict):
            for key in ("rows", "items", "attendees", "tickets"):
                if isinstance(body.get(key), list):
                    return body[key]
        return []


def _extract_detail(response: httpx.Response, fallback: str) -> str:
    try:
        data = response.json()
        if isinstance(data, dict) and data.get("detail"):
            return str(data["detail"])
    except Exception:
        pass
    return fallback

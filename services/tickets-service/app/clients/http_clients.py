"""Concrete httpx inter-service clients with explicit timeouts and correlation headers."""
from __future__ import annotations

from decimal import Decimal
from typing import Any

import httpx

from app.clients.protocols import (
    CapacityActionResult,
    CouponPreviewResult,
    SessionValidationResult,
    ZoneSnapshot,
)
from app.config import HTTP_CONNECT_TIMEOUT_SECONDS, HTTP_READ_TIMEOUT_SECONDS, load_settings
from app.exceptions import BadRequestError, ConflictError, NotFoundError, UpstreamServiceError
from app.logging_utils import get_request_id, log_json
from app.utils.pdf_qr import ProducerBranding
from app.utils.time_utils import parse_iso_to_lima, quantize_money


def _build_timeout() -> httpx.Timeout:
    return httpx.Timeout(
        connect=HTTP_CONNECT_TIMEOUT_SECONDS,
        read=HTTP_READ_TIMEOUT_SECONDS,
        write=HTTP_READ_TIMEOUT_SECONDS,
        pool=HTTP_CONNECT_TIMEOUT_SECONDS,
    )


def _internal_headers(token: str) -> dict[str, str]:
    headers = {"X-Internal-Token": token}
    req_id = get_request_id()
    if req_id:
        headers["X-Request-ID"] = req_id
    return headers


def _extract_error_detail(response: httpx.Response, fallback: str) -> str:
    try:
        body = response.json()
        if isinstance(body, dict):
            detail = body.get("detail") or body.get("message")
            if isinstance(detail, str) and detail.strip():
                return detail.strip()
    except Exception:
        pass
    return fallback


class HttpAuthClient:
    """HTTP client communicating with the identity service over internal REST."""

    def __init__(self, base_url: str | None = None, internal_token: str | None = None) -> None:
        cfg = load_settings()
        self._base_url = (base_url or cfg.auth_service_url).rstrip("/")
        self._internal_token = internal_token or cfg.internal_service_token
        self._service_name = cfg.service_name

    def validate_session(self, jti: str) -> SessionValidationResult:
        url = f"{self._base_url}/api/auth/internal/sessions/validate"
        try:
            with httpx.Client(timeout=_build_timeout()) as client:
                resp = client.post(
                    url,
                    json={"jti": jti},
                    headers=_internal_headers(self._internal_token),
                )
        except httpx.HTTPError as exc:
            log_json("ERROR", "auth_session_validate_failed", error=str(exc))
            raise UpstreamServiceError(
                "No se pudo validar la sesión con el servicio de autenticación",
                status_code=503,
            ) from exc

        if resp.status_code != 200:
            log_json("WARNING", "auth_session_validate_status", status_code=resp.status_code)
            return SessionValidationResult(valid=False, reason="session_validation_rejected")

        data = resp.json()
        return SessionValidationResult(
            valid=bool(data.get("valid", False)),
            user_id=data.get("user_id"),
            role=data.get("role"),
            full_name=data.get("full_name"),
            email=data.get("email"),
            reason=data.get("reason"),
        )

    def record_audit_log(
        self,
        *,
        action: str,
        entity_type: str,
        entity_id: str | None = None,
        actor_user_id: int | None = None,
        actor_email: str | None = None,
        actor_role: str | None = None,
        details: str | None = None,
        ip_address: str | None = None,
    ) -> None:
        url = f"{self._base_url}/api/auth/internal/audit-logs"
        payload = {
            "actor_user_id": actor_user_id,
            "actor_email": actor_email,
            "actor_role": actor_role,
            "service_name": self._service_name,
            "action": action,
            "entity_type": entity_type,
            "entity_id": str(entity_id) if entity_id is not None else None,
            "details": details,
            "ip_address": ip_address,
        }
        try:
            with httpx.Client(timeout=_build_timeout()) as client:
                resp = client.post(
                    url,
                    json=payload,
                    headers=_internal_headers(self._internal_token),
                )
            if resp.status_code >= 400:
                log_json(
                    "WARNING",
                    "audit_log_rejected",
                    action=action,
                    status_code=resp.status_code,
                )
        except httpx.HTTPError as exc:
            log_json("WARNING", "audit_log_unreachable", action=action, error=str(exc))


class HttpEventsClient:
    """HTTP client communicating with the events catalog and capacity service."""

    def __init__(self, base_url: str | None = None, internal_token: str | None = None) -> None:
        cfg = load_settings()
        self._base_url = (base_url or cfg.events_service_url).rstrip("/")
        self._internal_token = internal_token or cfg.internal_service_token

    def _fetch_event_fallback(self, event_id: int) -> dict[str, Any]:
        url = f"{self._base_url}/api/events/internal/events/{event_id}"
        with httpx.Client(timeout=_build_timeout()) as client:
            resp = client.get(url, headers=_internal_headers(self._internal_token))
        if resp.status_code == 404:
            raise NotFoundError("Evento no encontrado")
        if resp.status_code >= 400:
            raise UpstreamServiceError("Error al consultar datos del evento")
        return resp.json()

    def _parse_zone_snapshot(self, raw: dict[str, Any]) -> ZoneSnapshot:
        zone_obj = raw.get("zone") if isinstance(raw.get("zone"), dict) else raw
        event_obj = raw.get("event") if isinstance(raw.get("event"), dict) else {}

        zone_id = int(zone_obj.get("id") or zone_obj.get("zone_id"))
        event_id = int(zone_obj.get("event_id") or event_obj.get("id") or raw.get("event_id"))

        # If parent event metadata wasn't embedded in the zone response, fetch it cleanly
        has_event_fields = bool(
            (event_obj.get("title") or raw.get("event_title"))
            and (event_obj.get("start_at") or raw.get("event_start_at"))
            and (event_obj.get("status") or raw.get("event_status"))
        )
        if not has_event_fields:
            event_obj = self._fetch_event_fallback(event_id)

        zone_name = str(zone_obj.get("name") or zone_obj.get("zone_name") or "General")
        unit_price = quantize_money(zone_obj.get("price", zone_obj.get("unit_price", "0.00")))
        total_cap = int(zone_obj.get("total_capacity", 0))
        sold_cap = int(zone_obj.get("sold_capacity", 0))
        reserved_cap = int(zone_obj.get("reserved_capacity", 0))
        available_cap = int(
            zone_obj.get("available_capacity", max(0, total_cap - sold_cap - reserved_cap))
        )
        max_per_order = int(zone_obj.get("max_per_order", 1))

        event_title = str(event_obj.get("title") or raw.get("event_title") or "Evento")
        event_status = str(event_obj.get("status") or raw.get("event_status") or "borrador")
        raw_start = event_obj.get("start_at") or raw.get("event_start_at")
        event_start_at = parse_iso_to_lima(raw_start)
        venue = str(event_obj.get("venue") or raw.get("venue") or "")
        city = str(event_obj.get("city") or raw.get("city") or "Lima")
        organizer_id = int(event_obj.get("organizer_id") or raw.get("organizer_id") or 0)

        return ZoneSnapshot(
            zone_id=zone_id,
            event_id=event_id,
            zone_name=zone_name,
            unit_price=unit_price,
            total_capacity=total_cap,
            sold_capacity=sold_cap,
            reserved_capacity=reserved_cap,
            available_capacity=available_cap,
            max_per_order=max_per_order,
            event_title=event_title,
            event_status=event_status,
            event_start_at=event_start_at,
            venue=venue,
            city=city,
            organizer_id=organizer_id,
        )

    def get_zone_snapshot(self, zone_id: int) -> ZoneSnapshot:
        url = f"{self._base_url}/api/events/internal/zones/{zone_id}"
        try:
            with httpx.Client(timeout=_build_timeout()) as client:
                resp = client.get(url, headers=_internal_headers(self._internal_token))
        except httpx.HTTPError as exc:
            log_json("ERROR", "events_zone_lookup_failed", zone_id=zone_id, error=str(exc))
            raise UpstreamServiceError(
                "El servicio de eventos no está disponible en este momento", status_code=503
            ) from exc

        if resp.status_code == 404:
            raise NotFoundError("La zona seleccionada no existe")
        if resp.status_code >= 400:
            raise UpstreamServiceError(
                _extract_error_detail(resp, "No se pudo consultar la zona del evento")
            )
        return self._parse_zone_snapshot(resp.json())

    def _post_capacity_action(
        self,
        zone_id: int,
        action: str,
        payload: dict[str, Any],
    ) -> CapacityActionResult:
        url = f"{self._base_url}/api/events/internal/zones/{zone_id}/{action}"
        try:
            with httpx.Client(timeout=_build_timeout()) as client:
                resp = client.post(
                    url,
                    json=payload,
                    headers=_internal_headers(self._internal_token),
                )
        except httpx.HTTPError as exc:
            log_json(
                "ERROR",
                "events_capacity_call_failed",
                zone_id=zone_id,
                action=action,
                error=str(exc),
            )
            raise UpstreamServiceError(
                "No se pudo sincronizar el aforo con el servicio de eventos", status_code=503
            ) from exc

        if resp.status_code == 400:
            raise BadRequestError(_extract_error_detail(resp, "Cantidad inválida para la zona"))
        if resp.status_code == 404:
            raise NotFoundError(_extract_error_detail(resp, "Zona no encontrada"))
        if resp.status_code == 409:
            raise ConflictError(
                _extract_error_detail(resp, "Aforo insuficiente o evento no disponible")
            )
        if resp.status_code >= 400:
            raise UpstreamServiceError(
                _extract_error_detail(resp, "Error al actualizar aforo en el servicio de eventos")
            )

        data = resp.json()
        return CapacityActionResult(
            zone_id=int(data.get("zone_id", zone_id)),
            event_id=int(data.get("event_id", 0)),
            released=bool(data.get("released", False)),
            available_capacity=int(data.get("available_capacity", 0)),
            event_status=str(data.get("event_status", "")),
            reason=data.get("reason"),
        )

    def reserve_capacity(
        self,
        zone_id: int,
        quantity: int,
        order_id: int | None = None,
    ) -> CapacityActionResult:
        payload: dict[str, Any] = {"quantity": quantity}
        if order_id is not None:
            payload["order_id"] = order_id
        return self._post_capacity_action(zone_id, "reserve", payload)

    def confirm_sale(self, zone_id: int, quantity: int, order_id: int) -> CapacityActionResult:
        return self._post_capacity_action(
            zone_id,
            "confirm-sale",
            {"quantity": quantity, "order_id": order_id},
        )

    def release_capacity(
        self,
        zone_id: int,
        quantity: int,
        order_id: int | None,
        source: str,
    ) -> CapacityActionResult:
        payload: dict[str, Any] = {"quantity": quantity, "source": source}
        if order_id is not None:
            payload["order_id"] = order_id
        return self._post_capacity_action(zone_id, "release", payload)


class HttpPaymentsClient:
    """HTTP client communicating with the payments and settings service."""

    def __init__(self, base_url: str | None = None, internal_token: str | None = None) -> None:
        cfg = load_settings()
        self._base_url = (base_url or cfg.payments_service_url).rstrip("/")
        self._internal_token = internal_token or cfg.internal_service_token

    def preview_coupon(
        self,
        code: str,
        subtotal: Decimal,
        event_id: int | None = None,
    ) -> CouponPreviewResult:
        url = f"{self._base_url}/api/payments/internal/coupons/preview"
        payload: dict[str, Any] = {
            "code": code.strip().upper(),
            "subtotal": float(quantize_money(subtotal)),
            "event_id": event_id,
        }
        try:
            with httpx.Client(timeout=_build_timeout()) as client:
                resp = client.post(
                    url,
                    json=payload,
                    headers=_internal_headers(self._internal_token),
                )
        except httpx.HTTPError as exc:
            log_json("ERROR", "coupon_preview_failed", coupon_code=code, error=str(exc))
            raise UpstreamServiceError(
                "No se pudo validar el cupón en este momento", status_code=503
            ) from exc

        if resp.status_code in (400, 404, 409):
            raise BadRequestError(
                _extract_error_detail(resp, "Cupón promocional inválido, expirado o agotado")
            )
        if resp.status_code >= 400:
            raise UpstreamServiceError(
                _extract_error_detail(resp, "Error al consultar el cupón promocional")
            )

        data = resp.json()
        is_valid = bool(data.get("valid", True))
        if not is_valid:
            msg = data.get("message") or data.get("detail") or "Cupón promocional inválido o vencido"
            raise BadRequestError(str(msg))

        discount = quantize_money(data.get("discount_amount", "0.00"))
        final_amount = quantize_money(
            data.get("final_amount", max(Decimal("0.00"), quantize_money(subtotal) - discount))
        )
        return CouponPreviewResult(
            valid=True,
            discount_amount=discount,
            final_amount=final_amount,
            message=data.get("message"),
        )

    def get_producer_branding(self) -> ProducerBranding:
        """Fetch commercial producer settings for PDF tickets, with safe fallback."""
        url = f"{self._base_url}/api/payments/internal/settings"
        try:
            with httpx.Client(timeout=_build_timeout()) as client:
                resp = client.get(url, headers=_internal_headers(self._internal_token))
            if resp.status_code == 200:
                data = resp.json()
                return ProducerBranding(
                    business_name=str(data.get("business_name") or "TicketWave Perú"),
                    ruc=data.get("ruc"),
                    logo_url=data.get("logo_url"),
                    phone=data.get("phone"),
                    address=data.get("address"),
                    support_email=data.get("support_email"),
                )
            log_json("WARNING", "branding_fetch_non_200", status_code=resp.status_code)
        except httpx.HTTPError as exc:
            log_json("WARNING", "branding_fetch_fallback", error=str(exc))
        return ProducerBranding()

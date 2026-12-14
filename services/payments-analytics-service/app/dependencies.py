"""Dependency Injection providers for sibling clients and domain services."""
from __future__ import annotations

import os
from pathlib import Path

from fastapi import Depends

from app.clients.events_client import EventsClient
from app.clients.protocols import AuthGateway, EventsGateway, TicketsGateway
from app.clients.tickets_client import TicketsClient
from app.config import settings
from app.security import get_auth_client
from app.services.analytics_service import AnalyticsService
from app.services.coupon_service import CouponService
from app.services.payment_service import PaymentService
from app.services.settings_service import SettingsService


def get_tickets_client() -> TicketsGateway:
    return TicketsClient()


def get_events_client() -> EventsGateway:
    return EventsClient()


def get_upload_dir() -> Path:
    return Path(os.getenv("UPLOAD_DIR", str(settings.upload_dir)))


def get_coupon_service() -> CouponService:
    return CouponService()


def get_settings_service(upload_dir: Path = Depends(get_upload_dir)) -> SettingsService:
    return SettingsService(upload_dir=upload_dir)


def get_payment_service(
    tickets_client: TicketsGateway = Depends(get_tickets_client),
    auth_client: AuthGateway = Depends(get_auth_client),
    coupon_service: CouponService = Depends(get_coupon_service),
    settings_service: SettingsService = Depends(get_settings_service),
    upload_dir: Path = Depends(get_upload_dir),
) -> PaymentService:
    return PaymentService(
        tickets_client=tickets_client,
        auth_client=auth_client,
        coupon_service=coupon_service,
        settings_service=settings_service,
        upload_dir=upload_dir,
    )


def get_analytics_service(
    tickets_client: TicketsGateway = Depends(get_tickets_client),
    events_client: EventsGateway = Depends(get_events_client),
    settings_service: SettingsService = Depends(get_settings_service),
    upload_dir: Path = Depends(get_upload_dir),
) -> AnalyticsService:
    return AnalyticsService(
        tickets_client=tickets_client,
        events_client=events_client,
        settings_service=settings_service,
        upload_dir=upload_dir,
    )

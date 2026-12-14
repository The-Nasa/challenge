"""Platform/producer branding settings service (RF-31)."""
from __future__ import annotations

from pathlib import Path

from sqlalchemy.orm import Session

from app.config import (
    DEFAULT_ADDRESS,
    DEFAULT_BUSINESS_NAME,
    DEFAULT_PHONE,
    DEFAULT_RUC,
    DEFAULT_SUPPORT_EMAIL,
)
from app.models import PlatformSettings
from app.schemas import PlatformSettingsUpdate
from app.utils.time_utils import now_lima
from app.utils.uploads import resolve_logo_path_if_exists, save_validated_image


class SettingsService:
    """Manages singleton platform_settings row (id=1) and commercial logo uploads."""

    def __init__(self, upload_dir: Path) -> None:
        self.upload_dir = upload_dir

    def get_or_create_settings(self, db: Session) -> PlatformSettings:
        row = db.get(PlatformSettings, 1)
        if row is None:
            row = PlatformSettings(
                id=1,
                business_name=DEFAULT_BUSINESS_NAME,
                ruc=DEFAULT_RUC,
                logo_url=None,
                phone=DEFAULT_PHONE,
                address=DEFAULT_ADDRESS,
                support_email=DEFAULT_SUPPORT_EMAIL,
                updated_at=now_lima(),
            )
            db.add(row)
            db.commit()
            db.refresh(row)
        return row

    def update_settings(self, db: Session, payload: PlatformSettingsUpdate) -> PlatformSettings:
        row = self.get_or_create_settings(db)
        row.business_name = payload.business_name
        row.ruc = payload.ruc
        row.phone = payload.phone.strip() if payload.phone else None
        row.address = payload.address.strip() if payload.address else None
        row.support_email = str(payload.support_email) if payload.support_email else None
        row.updated_at = now_lima()
        db.commit()
        db.refresh(row)
        return row

    def upload_logo(self, db: Session, content: bytes) -> PlatformSettings:
        filename = save_validated_image(content, self.upload_dir)
        row = self.get_or_create_settings(db)
        row.logo_url = f"/api/payments/media/{filename}"
        row.updated_at = now_lima()
        db.commit()
        db.refresh(row)
        return row

    def get_logo_path(self, row: PlatformSettings) -> Path | None:
        return resolve_logo_path_if_exists(row.logo_url, self.upload_dir)

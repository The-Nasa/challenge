from __future__ import annotations

import json
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models import AuditLog, BusinessSettings, User
from app.utils.time_utils import now_utc


def _json_default(obj: Any) -> Any:
    return str(obj)


def record_audit(
    db: Session,
    entity_type: str,
    entity_id: Optional[int],
    action: str,
    user: Optional[User] = None,
    details: Optional[dict[str, Any]] = None,
) -> AuditLog:
    """Registra una entrada inmutable en audit_logs (RF-50)."""
    entry = AuditLog(
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        user_id=user.id if user else None,
        user_email=user.email if user else "system",
        details_json=json.dumps(details or {}, ensure_ascii=False, default=_json_default),
        created_at=now_utc(),
    )
    db.add(entry)
    return entry


def get_or_create_business_settings(db: Session) -> BusinessSettings:
    """Obtiene o crea el registro singleton (id=1) de business_settings (RF-49)."""
    biz = db.get(BusinessSettings, 1)
    if biz is None:
        biz = BusinessSettings(
            id=1,
            business_name="Mi Pensión de Comidas",
            ruc=None,
            logo_path=None,
            phone="",
            address="",
            default_non_delivery_policy="reponer",
            updated_at=now_utc(),
        )
        db.add(biz)
        db.commit()
        db.refresh(biz)
    return biz

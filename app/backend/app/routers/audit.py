from __future__ import annotations

import json
from datetime import date, datetime, time, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AuditLog, User
from app.security import require_admin
from app.utils.time_utils import LIMA_TZ, format_datetime_pe

router = APIRouter(prefix="/api/v1/audit-logs", tags=["Auditoría"])


@router.get("")
def list_audit_logs(
    entity_type: Optional[str] = Query(default=None),
    entity_id: Optional[int] = Query(default=None),
    user_id: Optional[int] = Query(default=None),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    stmt = select(AuditLog)
    if entity_type and entity_type.strip():
        stmt = stmt.where(AuditLog.entity_type == entity_type.strip().lower())
    if entity_id is not None:
        stmt = stmt.where(AuditLog.entity_id == entity_id)
    if user_id is not None:
        stmt = stmt.where(AuditLog.user_id == user_id)
    if date_from is not None:
        start_utc = datetime.combine(date_from, time.min, tzinfo=LIMA_TZ).astimezone(timezone.utc)
        stmt = stmt.where(AuditLog.created_at >= start_utc)
    if date_to is not None:
        end_utc = datetime.combine(date_to, time.max, tzinfo=LIMA_TZ).astimezone(timezone.utc)
        stmt = stmt.where(AuditLog.created_at <= end_utc)

    stmt = stmt.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit)
    logs = db.scalars(stmt).all()

    results = []
    for entry in logs:
        try:
            details_parsed = json.loads(entry.details_json) if entry.details_json else {}
        except json.JSONDecodeError:
            details_parsed = {}
        results.append(
            {
                "id": entry.id,
                "entity_type": entry.entity_type,
                "entity_id": entry.entity_id,
                "action": entry.action,
                "user_id": entry.user_id,
                "user_email": entry.user_email,
                "details": details_parsed,
                "details_json": entry.details_json,
                "created_at": entry.created_at.isoformat() if entry.created_at else None,
                "created_at_formatted": format_datetime_pe(entry.created_at),
            }
        )
    return results

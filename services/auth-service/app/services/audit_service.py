"""Audit logging domain service (RF-08)."""
from __future__ import annotations

import json
from datetime import date
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.config import DEFAULT_AUDIT_LIMIT, MAX_AUDIT_LIMIT, settings
from app.models import AuditLog, User
from app.schemas import AuditLogCreateInternal
from app.utils.time_utils import lima_date_end_utc, lima_date_start_utc, utc_now


class AuditDomainService:
    """Handles recording and querying cross-service audit logs."""

    @staticmethod
    def record(
        db: Session,
        *,
        action: str,
        entity_type: str,
        entity_id: str | int | None = None,
        actor: User | None = None,
        actor_user_id: int | None = None,
        actor_email: str | None = None,
        actor_role: str | None = None,
        service_name: str | None = None,
        details: dict[str, Any] | str | None = None,
        ip_address: str | None = None,
        commit: bool = False,
    ) -> AuditLog:
        """Append an audit log entry inside the current transaction."""
        resolved_details: str | None
        if isinstance(details, dict):
            resolved_details = json.dumps(details, ensure_ascii=False, default=str)
        else:
            resolved_details = details

        entry = AuditLog(
            actor_user_id=actor.id if actor is not None else actor_user_id,
            actor_email=actor.email if actor is not None else actor_email,
            actor_role=actor.role if actor is not None else actor_role,
            service_name=service_name or settings.service_name,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id) if entity_id is not None else None,
            details=resolved_details,
            ip_address=ip_address,
            created_at=utc_now(),
        )
        db.add(entry)
        if commit:
            db.commit()
            db.refresh(entry)
        return entry

    @staticmethod
    def ingest_internal(db: Session, payload: AuditLogCreateInternal) -> AuditLog:
        """Persist an audit event emitted by another microservice."""
        return AuditDomainService.record(
            db,
            action=payload.action,
            entity_type=payload.entity_type,
            entity_id=payload.entity_id,
            actor_user_id=payload.actor_user_id,
            actor_email=payload.actor_email,
            actor_role=payload.actor_role,
            service_name=payload.service_name,
            details=payload.details,
            ip_address=payload.ip_address,
            commit=True,
        )

    @staticmethod
    def list_logs(
        db: Session,
        *,
        service_name: str | None = None,
        action: str | None = None,
        entity_type: str | None = None,
        actor_user_id: int | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        limit: int = DEFAULT_AUDIT_LIMIT,
        offset: int = 0,
    ) -> list[AuditLog]:
        """Query audit logs newest-first with optional filters."""
        clamped_limit = max(1, min(limit, MAX_AUDIT_LIMIT))
        clamped_offset = max(0, offset)

        stmt = select(AuditLog)
        if service_name:
            stmt = stmt.where(AuditLog.service_name == service_name.strip())
        if action:
            stmt = stmt.where(AuditLog.action == action.strip())
        if entity_type:
            stmt = stmt.where(AuditLog.entity_type == entity_type.strip())
        if actor_user_id is not None:
            stmt = stmt.where(AuditLog.actor_user_id == actor_user_id)
        if date_from is not None:
            stmt = stmt.where(AuditLog.created_at >= lima_date_start_utc(date_from))
        if date_to is not None:
            stmt = stmt.where(AuditLog.created_at <= lima_date_end_utc(date_to))

        stmt = (
            stmt.order_by(desc(AuditLog.created_at), desc(AuditLog.id))
            .offset(clamped_offset)
            .limit(clamped_limit)
        )
        return list(db.scalars(stmt).all())

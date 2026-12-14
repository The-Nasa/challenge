"""Admin audit log query route (/api/auth/audit-logs)."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.config import DEFAULT_AUDIT_LIMIT, MAX_AUDIT_LIMIT
from app.database import get_db
from app.dependencies import require_roles
from app.models import User
from app.schemas import AuditLogOut, UserRole
from app.services.audit_service import AuditDomainService

router = APIRouter(prefix="/api/auth/audit-logs", tags=["Auditoría"])

admin_only = require_roles(UserRole.ADMIN)


@router.get(
    "",
    response_model=list[AuditLogOut],
    summary="Consultar registros de auditoría transversal (solo admin, RF-08)",
)
def list_audit_logs(
    service_name: str | None = Query(default=None),
    action: str | None = Query(default=None),
    entity_type: str | None = Query(default=None),
    actor_user_id: int | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    limit: int = Query(default=DEFAULT_AUDIT_LIMIT, ge=1, le=MAX_AUDIT_LIMIT),
    offset: int = Query(default=0, ge=0),
    _admin: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> list[AuditLogOut]:
    logs = AuditDomainService.list_logs(
        db,
        service_name=service_name,
        action=action,
        entity_type=entity_type,
        actor_user_id=actor_user_id,
        date_from=date_from,
        date_to=date_to,
        limit=limit,
        offset=offset,
    )
    return [AuditLogOut.model_validate(entry) for entry in logs]

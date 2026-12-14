"""Internal service-to-service routes protected by X-Internal-Token."""
from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import verify_internal_token
from app.schemas import (
    AuditLogCreateInternal,
    AuditLogOut,
    SessionValidateRequest,
    SessionValidateResponse,
    UserOut,
)
from app.services.audit_service import AuditDomainService
from app.services.auth_service import AuthDomainService
from app.services.user_service import UserAdminService

router = APIRouter(
    prefix="/api/auth/internal",
    tags=["Interno"],
    dependencies=[Depends(verify_internal_token)],
)


@router.post(
    "/sessions/validate",
    response_model=SessionValidateResponse,
    summary="Validación interna de sesión activa e inactividad (30 min)",
)
def validate_session_internal(
    payload: SessionValidateRequest,
    db: Session = Depends(get_db),
) -> SessionValidateResponse:
    validation, _user = AuthDomainService.validate_session(db, payload.jti)
    return validation


@router.post(
    "/audit-logs",
    response_model=AuditLogOut,
    status_code=status.HTTP_201_CREATED,
    summary="Ingesta interna de eventos de auditoría desde otros microservicios",
)
def ingest_audit_log_internal(
    payload: AuditLogCreateInternal,
    db: Session = Depends(get_db),
) -> AuditLogOut:
    entry = AuditDomainService.ingest_internal(db, payload)
    return AuditLogOut.model_validate(entry)


@router.get(
    "/users/{user_id}",
    response_model=UserOut,
    summary="Consulta interna de datos básicos de usuario",
)
def get_user_internal(
    user_id: int,
    db: Session = Depends(get_db),
) -> UserOut:
    user = UserAdminService.get_user_or_404(db, user_id)
    return UserOut.model_validate(user)

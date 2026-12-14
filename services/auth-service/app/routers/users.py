"""Admin user management routes (/api/auth/users/*)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_client_ip, require_roles
from app.models import User
from app.schemas import AdminCreateUserRequest, AdminUpdateUserRequest, UserOut, UserRole
from app.services.user_service import UserAdminService

router = APIRouter(prefix="/api/auth/users", tags=["Usuarios"])

admin_only = require_roles(UserRole.ADMIN)


@router.get("", response_model=list[UserOut], summary="Listar usuarios (solo admin, RF-05)")
def list_users(
    role: UserRole | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    search: str | None = Query(default=None),
    _admin: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> list[UserOut]:
    users = UserAdminService.list_users(db, role=role, is_active=is_active, search=search)
    return [UserOut.model_validate(u) for u in users]


@router.post(
    "",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    summary="Crear usuario con rol asignado (solo admin, RF-05, RF-07)",
)
def create_user(
    payload: AdminCreateUserRequest,
    request: Request,
    admin: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> UserOut:
    user = UserAdminService.create_user(
        db,
        payload,
        actor=admin,
        ip_address=get_client_ip(request),
    )
    return UserOut.model_validate(user)


@router.get("/{user_id}", response_model=UserOut, summary="Obtener usuario por ID (solo admin, RF-05)")
def get_user(
    user_id: int,
    _admin: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> UserOut:
    user = UserAdminService.get_user_or_404(db, user_id)
    return UserOut.model_validate(user)


@router.patch(
    "/{user_id}",
    response_model=UserOut,
    summary="Editar usuario o activar/desactivar cuenta (solo admin, RF-05)",
)
def update_user(
    user_id: int,
    payload: AdminUpdateUserRequest,
    request: Request,
    admin: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> UserOut:
    user = UserAdminService.update_user(
        db,
        user_id,
        payload,
        actor=admin,
        ip_address=get_client_ip(request),
    )
    return UserOut.model_validate(user)


@router.post(
    "/{user_id}/unlock",
    response_model=UserOut,
    summary="Desbloquear cuenta bloqueada por intentos fallidos (solo admin, RF-05, RF-06)",
)
def unlock_user(
    user_id: int,
    request: Request,
    admin: User = Depends(admin_only),
    db: Session = Depends(get_db),
) -> UserOut:
    user = UserAdminService.unlock_user(
        db,
        user_id,
        actor=admin,
        ip_address=get_client_ip(request),
    )
    return UserOut.model_validate(user)

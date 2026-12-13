from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import AppException
from app.database import get_db
from app.models import User
from app.schemas import StatusToggleRequest, UserCreateRequest, UserUpdateRequest
from app.security import hash_password, require_admin, revoke_all_user_sessions
from app.services.audit_service import record_audit
from app.utils.time_utils import ensure_utc, now_utc

router = APIRouter(prefix="/api/v1/users", tags=["Usuarios"])


def _serialize_user(user: User) -> dict:
    locked = ensure_utc(user.locked_until)
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "role": user.role,
        "is_active": user.is_active,
        "failed_login_attempts": user.failed_login_attempts,
        "locked_until": locked.isoformat() if locked else None,
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


def _count_active_admins(db: Session, exclude_user_id: int | None = None) -> int:
    stmt = select(func.count(User.id)).where(User.role == "admin", User.is_active.is_(True))
    if exclude_user_id is not None:
        stmt = stmt.where(User.id != exclude_user_id)
    return int(db.scalar(stmt) or 0)


@router.get("")
def list_users(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    users = db.scalars(select(User).order_by(User.id.asc())).all()
    return [_serialize_user(u) for u in users]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_user(
    req: UserCreateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    email = req.email.strip().lower()
    exists = db.scalar(select(User).where(User.email == email))
    if exists is not None:
        raise AppException(409, "Ya existe un usuario registrado con ese correo electrónico", code="DUPLICATE_EMAIL")

    now = now_utc()
    new_user = User(
        full_name=req.full_name,
        email=email,
        password_hash=hash_password(req.password),
        role=req.role,
        is_active=True,
        failed_login_attempts=0,
        locked_until=None,
        created_at=now,
        updated_at=now,
    )
    db.add(new_user)
    db.flush()
    record_audit(
        db=db,
        entity_type="user",
        entity_id=new_user.id,
        action="CREATE",
        user=admin,
        details={"email": new_user.email, "role": new_user.role},
    )
    db.commit()
    db.refresh(new_user)
    return _serialize_user(new_user)


@router.put("/{user_id}")
def update_user(
    user_id: int,
    req: UserUpdateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    target = db.get(User, user_id)
    if target is None:
        raise AppException(404, "Usuario no encontrado", code="USER_NOT_FOUND")

    if req.is_active is False and target.id == admin.id:
        raise AppException(400, "No puede desactivar su propia cuenta de administrador", code="CANNOT_DEACTIVATE_SELF")

    will_be_active = target.is_active if req.is_active is None else req.is_active
    will_be_role = target.role if req.role is None else req.role
    if target.role == "admin" and (not will_be_active or will_be_role != "admin"):
        if _count_active_admins(db, exclude_user_id=target.id) == 0:
            raise AppException(400, "Debe permanecer al menos un administrador activo en el sistema", code="LAST_ADMIN")

    if req.email is not None:
        new_email = req.email.strip().lower()
        conflict = db.scalar(select(User).where(User.email == new_email, User.id != target.id))
        if conflict is not None:
            raise AppException(409, "El correo electrónico ya está en uso por otro usuario", code="DUPLICATE_EMAIL")
        target.email = new_email

    if req.full_name is not None:
        target.full_name = req.full_name.strip()
    if req.password is not None:
        target.password_hash = hash_password(req.password)
    if req.role is not None:
        target.role = req.role
    if req.is_active is not None:
        target.is_active = req.is_active
        if not req.is_active:
            revoke_all_user_sessions(db, target.id)
    if req.unlock:
        target.failed_login_attempts = 0
        target.locked_until = None

    target.updated_at = now_utc()
    record_audit(
        db=db,
        entity_type="user",
        entity_id=target.id,
        action="UPDATE",
        user=admin,
        details={"email": target.email, "role": target.role, "is_active": target.is_active},
    )
    db.commit()
    db.refresh(target)
    return _serialize_user(target)


@router.patch("/{user_id}/status")
def toggle_user_status(
    user_id: int,
    req: StatusToggleRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    target = db.get(User, user_id)
    if target is None:
        raise AppException(404, "Usuario no encontrado", code="USER_NOT_FOUND")

    if not req.is_active and target.id == admin.id:
        raise AppException(400, "No puede desactivar su propia cuenta", code="CANNOT_DEACTIVATE_SELF")

    if not req.is_active and target.role == "admin":
        if _count_active_admins(db, exclude_user_id=target.id) == 0:
            raise AppException(400, "Debe permanecer al menos un administrador activo en el sistema", code="LAST_ADMIN")

    target.is_active = req.is_active
    target.updated_at = now_utc()
    if not req.is_active:
        revoke_all_user_sessions(db, target.id)

    record_audit(
        db=db,
        entity_type="user",
        entity_id=target.id,
        action="ACTIVATE" if req.is_active else "DEACTIVATE",
        user=admin,
        details={"email": target.email, "is_active": req.is_active},
    )
    db.commit()
    db.refresh(target)
    return _serialize_user(target)

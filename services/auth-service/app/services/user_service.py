"""Admin user management domain service (RF-04, RF-05, RF-07)."""
from __future__ import annotations

from sqlalchemy import desc, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import Settings, settings
from app.exceptions import AppException
from app.models import User
from app.schemas import AdminCreateUserRequest, AdminUpdateUserRequest, UserRole
from app.security import hash_password
from app.services.audit_service import AuditDomainService
from app.services.auth_service import AuthDomainService
from app.utils.time_utils import utc_now


class UserAdminService:
    """Handles administrative CRUD, account status toggles, and unlocking."""

    @staticmethod
    def list_users(
        db: Session,
        *,
        role: UserRole | None = None,
        is_active: bool | None = None,
        search: str | None = None,
    ) -> list[User]:
        """List users with optional role, active status, and text search filters."""
        stmt = select(User)
        if role is not None:
            stmt = stmt.where(User.role == role.value)
        if is_active is not None:
            stmt = stmt.where(User.is_active.is_(is_active))
        if search and search.strip():
            term = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    User.full_name.ilike(term),
                    User.email.ilike(term),
                    User.dni.ilike(term),
                    User.phone.ilike(term),
                )
            )
        stmt = stmt.order_by(desc(User.created_at), desc(User.id))
        return list(db.scalars(stmt).all())

    @staticmethod
    def get_user_or_404(db: Session, user_id: int) -> User:
        """Fetch a user by ID or raise 404 Not Found."""
        user = db.get(User, user_id)
        if user is None:
            raise AppException(
                status_code=404,
                detail="Usuario no encontrado",
                code="USER_NOT_FOUND",
            )
        return user

    @staticmethod
    def create_user(
        db: Session,
        payload: AdminCreateUserRequest,
        *,
        actor: User,
        ip_address: str | None = None,
        cfg: Settings = settings,
    ) -> User:
        """Create a user with an assigned role (admin only)."""
        AuthDomainService.ensure_unique_identity(
            db,
            email=payload.email,
            dni=payload.dni,
            phone=payload.phone,
        )

        now = utc_now()
        user = User(
            full_name=payload.full_name,
            dni=payload.dni,
            phone=payload.phone,
            email=payload.email,
            password_hash=hash_password(payload.password, rounds=cfg.bcrypt_rounds),
            role=payload.role.value,
            is_active=payload.is_active,
            failed_login_attempts=0,
            locked_until=None,
            created_at=now,
            updated_at=now,
        )
        db.add(user)
        try:
            db.flush()
        except IntegrityError as exc:
            db.rollback()
            raise AppException(
                status_code=409,
                detail="El correo, DNI o celular ya se encuentra registrado",
                code="DUPLICATE_IDENTITY",
            ) from exc

        AuditDomainService.record(
            db,
            action="ADMIN_USER_CREATED",
            entity_type="user",
            entity_id=user.id,
            actor=actor,
            details={"created_email": user.email, "role": user.role, "is_active": user.is_active},
            ip_address=ip_address,
        )
        db.commit()
        db.refresh(user)
        return user

    @staticmethod
    def update_user(
        db: Session,
        user_id: int,
        payload: AdminUpdateUserRequest,
        *,
        actor: User,
        ip_address: str | None = None,
        cfg: Settings = settings,
    ) -> User:
        """Update user profile, role, password, or active state (admin only)."""
        user = UserAdminService.get_user_or_404(db, user_id)

        if user.id == actor.id and payload.is_active is False:
            raise AppException(
                status_code=400,
                detail="No puedes desactivar tu propia cuenta de administrador",
                code="SELF_DEACTIVATION_FORBIDDEN",
            )

        AuthDomainService.ensure_unique_identity(
            db,
            email=payload.email if payload.email != user.email else None,
            dni=payload.dni if payload.dni != user.dni else None,
            phone=payload.phone if payload.phone != user.phone else None,
            exclude_user_id=user.id,
        )

        changed_fields: list[str] = []
        should_revoke_sessions = False

        if payload.full_name is not None:
            user.full_name = payload.full_name
            changed_fields.append("full_name")
        if payload.dni is not None:
            user.dni = payload.dni
            changed_fields.append("dni")
        if payload.phone is not None:
            user.phone = payload.phone
            changed_fields.append("phone")
        if payload.email is not None:
            user.email = payload.email
            changed_fields.append("email")
        if payload.role is not None:
            user.role = payload.role.value
            changed_fields.append("role")
        if payload.is_active is not None:
            if user.is_active and not payload.is_active:
                should_revoke_sessions = True
            user.is_active = payload.is_active
            changed_fields.append("is_active")
        if payload.password is not None:
            user.password_hash = hash_password(payload.password, rounds=cfg.bcrypt_rounds)
            changed_fields.append("password")
            should_revoke_sessions = True

        user.updated_at = utc_now()

        if should_revoke_sessions:
            AuthDomainService.revoke_all_user_sessions(db, user.id)

        try:
            db.flush()
        except IntegrityError as exc:
            db.rollback()
            raise AppException(
                status_code=409,
                detail="El correo, DNI o celular ya se encuentra registrado",
                code="DUPLICATE_IDENTITY",
            ) from exc

        AuditDomainService.record(
            db,
            action="ADMIN_USER_UPDATED",
            entity_type="user",
            entity_id=user.id,
            actor=actor,
            details={"changed_fields": changed_fields, "is_active": user.is_active, "role": user.role},
            ip_address=ip_address,
        )
        db.commit()
        db.refresh(user)
        return user

    @staticmethod
    def unlock_user(
        db: Session,
        user_id: int,
        *,
        actor: User,
        ip_address: str | None = None,
    ) -> User:
        """Reset failed attempts and clear temporary lockout (RF-05, RF-06)."""
        user = UserAdminService.get_user_or_404(db, user_id)
        user.failed_login_attempts = 0
        user.locked_until = None
        user.updated_at = utc_now()

        AuditDomainService.record(
            db,
            action="ADMIN_USER_UNLOCKED",
            entity_type="user",
            entity_id=user.id,
            actor=actor,
            details={"unlocked_email": user.email},
            ip_address=ip_address,
        )
        db.commit()
        db.refresh(user)
        return user

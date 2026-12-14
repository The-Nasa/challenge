"""Authentication, session lifecycle, lockout, password reset, and bootstrap seeding."""
from __future__ import annotations

import math
import uuid
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import (
    LOCKOUT_DURATION_MINUTES,
    MAX_FAILED_LOGIN_ATTEMPTS,
    RESET_TOKEN_TTL_MINUTES,
    Settings,
    settings,
)
from app.exceptions import AppException
from app.logging_utils import log_json
from app.models import PasswordResetToken, User, UserSession
from app.schemas import (
    AuthTokenResponse,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    SessionValidateResponse,
    UserOut,
    UserRole,
)
from app.security import (
    create_access_token,
    generate_reset_token,
    hash_password,
    hash_reset_token,
    verify_password,
)
from app.services.audit_service import AuditDomainService
from app.utils.time_utils import ensure_utc, utc_now


class AuthDomainService:
    """Core identity, authentication, session, and password-recovery workflows."""

    @staticmethod
    def ensure_unique_identity(
        db: Session,
        *,
        email: str | None = None,
        dni: str | None = None,
        phone: str | None = None,
        exclude_user_id: int | None = None,
    ) -> None:
        """Validate uniqueness of email, DNI, and phone (RF-07)."""
        if email is not None:
            stmt = select(User.id).where(User.email == email)
            if exclude_user_id is not None:
                stmt = stmt.where(User.id != exclude_user_id)
            if db.scalar(stmt) is not None:
                raise AppException(
                    status_code=409,
                    detail="El correo electrónico ya está registrado",
                    code="DUPLICATE_EMAIL",
                )

        if dni is not None:
            stmt = select(User.id).where(User.dni == dni)
            if exclude_user_id is not None:
                stmt = stmt.where(User.id != exclude_user_id)
            if db.scalar(stmt) is not None:
                raise AppException(
                    status_code=409,
                    detail="El DNI ya está registrado",
                    code="DUPLICATE_DNI",
                )

        if phone is not None:
            stmt = select(User.id).where(User.phone == phone)
            if exclude_user_id is not None:
                stmt = stmt.where(User.id != exclude_user_id)
            if db.scalar(stmt) is not None:
                raise AppException(
                    status_code=409,
                    detail="El número de celular ya está registrado",
                    code="DUPLICATE_PHONE",
                )

    @staticmethod
    def _create_session_and_token(
        db: Session,
        user: User,
        *,
        cfg: Settings = settings,
    ) -> AuthTokenResponse:
        now = utc_now()
        jti = str(uuid.uuid4())
        session = UserSession(
            jti=jti,
            user_id=user.id,
            is_revoked=False,
            created_at=now,
            last_activity_at=now,
            revoked_at=None,
        )
        db.add(session)
        token = create_access_token(
            user_id=user.id,
            jti=jti,
            role=user.role,
            email=user.email,
            full_name=user.full_name,
            cfg=cfg,
        )
        return AuthTokenResponse(
            access_token=token,
            token_type="bearer",
            expires_in_minutes=cfg.session_inactivity_minutes,
            user=UserOut.model_validate(user),
        )

    @staticmethod
    def revoke_all_user_sessions(db: Session, user_id: int) -> None:
        """Revoke all active sessions belonging to a user."""
        now = utc_now()
        db.execute(
            update(UserSession)
            .where(UserSession.user_id == user_id, UserSession.is_revoked.is_(False))
            .values(is_revoked=True, revoked_at=now)
        )

    @staticmethod
    def register_buyer(
        db: Session,
        payload: RegisterRequest,
        *,
        ip_address: str | None = None,
        cfg: Settings = settings,
    ) -> AuthTokenResponse:
        """Register a new public buyer (fixed role='comprador') and issue a live session."""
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
            role=UserRole.COMPRADOR.value,
            is_active=True,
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

        auth_response = AuthDomainService._create_session_and_token(db, user, cfg=cfg)
        AuditDomainService.record(
            db,
            action="AUTH_REGISTER",
            entity_type="user",
            entity_id=user.id,
            actor=user,
            details={"role": user.role},
            ip_address=ip_address,
        )
        db.commit()
        db.refresh(user)
        return AuthTokenResponse(
            access_token=auth_response.access_token,
            token_type=auth_response.token_type,
            expires_in_minutes=auth_response.expires_in_minutes,
            user=UserOut.model_validate(user),
        )

    @staticmethod
    def login(
        db: Session,
        payload: LoginRequest,
        *,
        ip_address: str | None = None,
        cfg: Settings = settings,
    ) -> AuthTokenResponse:
        """Authenticate credentials with 5-failure 15-minute lockout (RF-01, RF-06)."""
        user = db.scalar(select(User).where(User.email == payload.email))
        if user is None:
            raise AppException(
                status_code=401,
                detail="Credenciales inválidas",
                code="INVALID_CREDENTIALS",
            )

        if not user.is_active:
            raise AppException(
                status_code=403,
                detail="Cuenta desactivada por el administrador",
                code="ACCOUNT_INACTIVE",
            )

        now = utc_now()
        locked_until = ensure_utc(user.locked_until)
        if locked_until is not None and locked_until > now:
            remaining_minutes = max(1, math.ceil((locked_until - now).total_seconds() / 60))
            raise AppException(
                status_code=423,
                detail=(
                    f"Cuenta bloqueada temporalmente por intentos fallidos. "
                    f"Intenta nuevamente en {remaining_minutes} minuto(s)."
                ),
                code="ACCOUNT_LOCKED",
            )

        if not verify_password(payload.password, user.password_hash):
            if locked_until is not None and locked_until <= now:
                user.failed_login_attempts = 0
                user.locked_until = None

            user.failed_login_attempts += 1
            user.updated_at = now

            if user.failed_login_attempts >= MAX_FAILED_LOGIN_ATTEMPTS:
                user.locked_until = now + timedelta(minutes=LOCKOUT_DURATION_MINUTES)
                AuditDomainService.record(
                    db,
                    action="AUTH_ACCOUNT_LOCKED",
                    entity_type="user",
                    entity_id=user.id,
                    actor=user,
                    details={
                        "failed_login_attempts": user.failed_login_attempts,
                        "lockout_minutes": LOCKOUT_DURATION_MINUTES,
                    },
                    ip_address=ip_address,
                )
                db.commit()
                raise AppException(
                    status_code=423,
                    detail=(
                        f"Cuenta bloqueada temporalmente por {LOCKOUT_DURATION_MINUTES} minutos "
                        f"tras {MAX_FAILED_LOGIN_ATTEMPTS} intentos fallidos consecutivos."
                    ),
                    code="ACCOUNT_LOCKED",
                )

            db.commit()
            raise AppException(
                status_code=401,
                detail="Credenciales inválidas",
                code="INVALID_CREDENTIALS",
            )

        user.failed_login_attempts = 0
        user.locked_until = None
        user.updated_at = now

        auth_response = AuthDomainService._create_session_and_token(db, user, cfg=cfg)
        AuditDomainService.record(
            db,
            action="AUTH_LOGIN",
            entity_type="user",
            entity_id=user.id,
            actor=user,
            ip_address=ip_address,
        )
        db.commit()
        db.refresh(user)
        return AuthTokenResponse(
            access_token=auth_response.access_token,
            token_type=auth_response.token_type,
            expires_in_minutes=auth_response.expires_in_minutes,
            user=UserOut.model_validate(user),
        )

    @staticmethod
    def logout(
        db: Session,
        *,
        user: User,
        jti: str,
        ip_address: str | None = None,
    ) -> None:
        """Revoke the current JWT session in auth_db (RF-02)."""
        now = utc_now()
        session = db.scalar(select(UserSession).where(UserSession.jti == jti))
        if session is not None and not session.is_revoked:
            session.is_revoked = True
            session.revoked_at = now
        AuditDomainService.record(
            db,
            action="AUTH_LOGOUT",
            entity_type="user",
            entity_id=user.id,
            actor=user,
            details={"jti": jti},
            ip_address=ip_address,
        )
        db.commit()

    @staticmethod
    def validate_session(
        db: Session,
        jti: str,
        *,
        cfg: Settings = settings,
    ) -> tuple[SessionValidateResponse, User | None]:
        """Validate session status, user activity, and 30-min sliding inactivity window."""
        session = db.scalar(select(UserSession).where(UserSession.jti == jti))
        if session is None:
            return SessionValidateResponse(valid=False, reason="session_not_found"), None

        if session.is_revoked:
            return SessionValidateResponse(valid=False, reason="session_revoked"), None

        user = db.get(User, session.user_id)
        now = utc_now()
        if user is None or not user.is_active:
            session.is_revoked = True
            session.revoked_at = now
            db.commit()
            return SessionValidateResponse(valid=False, reason="user_inactive"), None

        last_activity = ensure_utc(session.last_activity_at)
        inactivity_limit = timedelta(minutes=cfg.session_inactivity_minutes)
        if last_activity is None or (now - last_activity) > inactivity_limit:
            session.is_revoked = True
            session.revoked_at = now
            db.commit()
            return SessionValidateResponse(valid=False, reason="session_inactive"), None

        session.last_activity_at = now
        db.commit()
        return (
            SessionValidateResponse(
                valid=True,
                user_id=user.id,
                role=user.role,
                full_name=user.full_name,
                email=user.email,
                reason=None,
            ),
            user,
        )

    @staticmethod
    def request_password_reset(
        db: Session,
        payload: ForgotPasswordRequest,
        *,
        ip_address: str | None = None,
        cfg: Settings = settings,
    ) -> ForgotPasswordResponse:
        """Issue a single-use SHA-256 password recovery token valid for 30 minutes (RF-03)."""
        generic_message = "Si el correo electrónico está registrado, se ha generado un token de recuperación."
        user = db.scalar(select(User).where(User.email == payload.email))
        if user is None or not user.is_active:
            return ForgotPasswordResponse(detail=generic_message)

        now = utc_now()
        raw_token, token_hash = generate_reset_token()
        token_record = PasswordResetToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=now + timedelta(minutes=RESET_TOKEN_TTL_MINUTES),
            used_at=None,
            created_at=now,
        )
        db.add(token_record)
        AuditDomainService.record(
            db,
            action="AUTH_PASSWORD_RESET_REQUESTED",
            entity_type="user",
            entity_id=user.id,
            actor=user,
            ip_address=ip_address,
        )
        db.commit()

        return ForgotPasswordResponse(
            detail=generic_message,
            reset_token=raw_token if cfg.expose_reset_token else None,
            expires_in_minutes=RESET_TOKEN_TTL_MINUTES if cfg.expose_reset_token else None,
        )

    @staticmethod
    def reset_password(
        db: Session,
        payload: ResetPasswordRequest,
        *,
        ip_address: str | None = None,
        cfg: Settings = settings,
    ) -> None:
        """Consume a single-use reset token, update password, and revoke active sessions (RF-03)."""
        token_hash = hash_reset_token(payload.token)
        token_record = db.scalar(
            select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
        )
        now = utc_now()
        if (
            token_record is None
            or token_record.used_at is not None
            or ensure_utc(token_record.expires_at) is None
            or ensure_utc(token_record.expires_at) <= now  # type: ignore[operator]
        ):
            raise AppException(
                status_code=400,
                detail="Token inválido, expirado o ya utilizado",
                code="INVALID_RESET_TOKEN",
            )

        user = db.get(User, token_record.user_id)
        if user is None or not user.is_active:
            raise AppException(
                status_code=400,
                detail="Token inválido, expirado o ya utilizado",
                code="INVALID_RESET_TOKEN",
            )

        user.password_hash = hash_password(payload.new_password, rounds=cfg.bcrypt_rounds)
        user.failed_login_attempts = 0
        user.locked_until = None
        user.updated_at = now
        token_record.used_at = now
        AuthDomainService.revoke_all_user_sessions(db, user.id)

        AuditDomainService.record(
            db,
            action="AUTH_PASSWORD_RESET",
            entity_type="user",
            entity_id=user.id,
            actor=user,
            ip_address=ip_address,
        )
        db.commit()

    @staticmethod
    def seed_initial_admin(db: Session, *, cfg: Settings = settings) -> User | None:
        """Idempotently bootstrap initial admin user from environment variables."""
        if not cfg.admin_password:
            log_json("INFO", "admin_seed_skipped", reason="ADMIN_PASSWORD_not_set")
            return None

        existing = db.scalar(
            select(User).where(
                (User.email == cfg.admin_email)
                | (User.dni == cfg.admin_dni)
                | (User.phone == cfg.admin_phone)
            )
        )
        if existing is not None:
            log_json("INFO", "admin_seed_exists", email=existing.email, user_id=existing.id)
            return existing

        now = utc_now()
        admin = User(
            full_name=cfg.admin_full_name,
            dni=cfg.admin_dni,
            phone=cfg.admin_phone,
            email=cfg.admin_email,
            password_hash=hash_password(cfg.admin_password, rounds=cfg.bcrypt_rounds),
            role=UserRole.ADMIN.value,
            is_active=True,
            failed_login_attempts=0,
            locked_until=None,
            created_at=now,
            updated_at=now,
        )
        db.add(admin)
        try:
            db.flush()
            AuditDomainService.record(
                db,
                action="AUTH_ADMIN_SEEDED",
                entity_type="user",
                entity_id=admin.id,
                actor=admin,
                details={"email": admin.email},
            )
            db.commit()
            db.refresh(admin)
            log_json("INFO", "admin_seed_created", email=admin.email, user_id=admin.id)
            return admin
        except IntegrityError:
            db.rollback()
            log_json("INFO", "admin_seed_race_resolved", email=cfg.admin_email)
            return db.scalar(select(User).where(User.email == cfg.admin_email))

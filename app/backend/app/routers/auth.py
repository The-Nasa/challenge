from __future__ import annotations

import secrets
from datetime import timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import AppException, settings
from app.database import get_db
from app.models import PasswordResetToken, User
from app.schemas import ForgotPasswordRequest, LoginRequest, ResetPasswordRequest
from app.security import (
    AuthContext,
    create_user_session,
    get_current_auth_context,
    hash_password,
    hash_reset_token,
    revoke_all_user_sessions,
    send_reset_email,
    verify_password,
)
from app.utils.time_utils import ensure_utc, format_datetime_pe, now_utc

router = APIRouter(prefix="/api/v1/auth", tags=["Autenticación"])


def _serialize_user_short(user: User) -> dict:
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "role": user.role,
        "is_active": user.is_active,
    }


@router.post("/login")
def login(req: LoginRequest, db: Session = Depends(get_db)):
    email = req.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    now = now_utc()

    if user is None:
        raise AppException(401, "Correo o contraseña incorrectos", code="INVALID_CREDENTIALS")

    if not user.is_active:
        raise AppException(401, "El usuario se encuentra desactivado", code="USER_INACTIVE")

    locked_until = ensure_utc(user.locked_until)
    if locked_until is not None and locked_until > now:
        raise AppException(
            423,
            f"Cuenta bloqueada temporalmente por exceso de intentos fallidos. Intente después de {format_datetime_pe(locked_until)}",
            code="ACCOUNT_LOCKED",
        )

    if locked_until is not None and locked_until <= now:
        user.failed_login_attempts = 0
        user.locked_until = None

    if not verify_password(req.password, user.password_hash):
        user.failed_login_attempts += 1
        user.updated_at = now
        if user.failed_login_attempts >= settings.login_max_attempts:
            user.locked_until = now + timedelta(minutes=settings.login_lockout_minutes)
            db.commit()
            raise AppException(
                423,
                f"Cuenta bloqueada por {settings.login_lockout_minutes} minutos tras {settings.login_max_attempts} intentos fallidos",
                code="ACCOUNT_LOCKED",
            )
        db.commit()
        raise AppException(401, "Correo o contraseña incorrectos", code="INVALID_CREDENTIALS")

    user.failed_login_attempts = 0
    user.locked_until = None
    user.updated_at = now
    token, _session = create_user_session(db, user)
    db.commit()

    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in_minutes": settings.session_inactivity_minutes,
        "user": _serialize_user_short(user),
    }


@router.post("/logout")
def logout(auth: AuthContext = Depends(get_current_auth_context), db: Session = Depends(get_db)):
    auth.session.revoked_at = now_utc()
    db.commit()
    return {"message": "Sesión cerrada correctamente"}


@router.get("/me")
def get_me(auth: AuthContext = Depends(get_current_auth_context)):
    expires_at = ensure_utc(auth.session.expires_at)
    return {
        "id": auth.user.id,
        "full_name": auth.user.full_name,
        "email": auth.user.email,
        "role": auth.user.role,
        "is_active": auth.user.is_active,
        "session_expires_at": expires_at.isoformat() if expires_at else None,
    }


@router.post("/forgot-password")
def forgot_password(req: ForgotPasswordRequest, db: Session = Depends(get_db)):
    email = req.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    demo_token = None

    if user is not None and user.is_active:
        raw_token = secrets.token_urlsafe(32)
        now = now_utc()
        reset_record = PasswordResetToken(
            user_id=user.id,
            token_hash=hash_reset_token(raw_token),
            expires_at=now + timedelta(minutes=settings.reset_token_expire_minutes),
            used_at=None,
            created_at=now,
        )
        db.add(reset_record)
        db.commit()

        reset_url = f"{settings.app_public_url}/reset-password?token={raw_token}"
        send_reset_email(user.email, reset_url)
        if not settings.smtp_host:
            demo_token = raw_token

    return {
        "message": "Si el correo existe, se enviaron instrucciones para restablecer la contraseña.",
        "demo_reset_token": demo_token,
    }


@router.post("/reset-password")
def reset_password(req: ResetPasswordRequest, db: Session = Depends(get_db)):
    token_hash = hash_reset_token(req.token.strip())
    record = db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash))
    now = now_utc()

    if record is None or record.used_at is not None:
        raise AppException(400, "El token de recuperación es inválido o ya fue utilizado", code="INVALID_RESET_TOKEN")

    expires_at = ensure_utc(record.expires_at)
    if expires_at is None or now > expires_at:
        raise AppException(400, "El token de recuperación ha expirado", code="RESET_TOKEN_EXPIRED")

    user = db.get(User, record.user_id)
    if user is None or not user.is_active:
        raise AppException(400, "Usuario no válido para restablecimiento", code="INVALID_USER")

    user.password_hash = hash_password(req.new_password)
    user.failed_login_attempts = 0
    user.locked_until = None
    user.updated_at = now
    record.used_at = now
    revoke_all_user_sessions(db, user.id)
    db.commit()

    return {"message": "Contraseña actualizada correctamente"}

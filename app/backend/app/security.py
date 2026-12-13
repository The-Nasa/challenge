from __future__ import annotations

import hashlib
import logging
import smtplib
import uuid
from dataclasses import dataclass
from datetime import timedelta
from email.message import EmailMessage
from typing import Optional

import bcrypt
import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import AppException, settings
from app.database import get_db
from app.models import User, UserSession
from app.utils.time_utils import ensure_utc, now_utc

logger = logging.getLogger("pension.security")

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class AuthContext:
    user: User
    session: UserSession


def hash_password(password: str) -> str:
    hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12))
    return hashed.decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def hash_reset_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_access_token(user_id: int, session_id: str, role: str) -> str:
    now = now_utc()
    payload = {
        "sub": str(user_id),
        "sid": session_id,
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=settings.jwt_absolute_hours)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def create_user_session(db: Session, user: User) -> tuple[str, UserSession]:
    now = now_utc()
    session_id = str(uuid.uuid4())
    user_session = UserSession(
        id=session_id,
        user_id=user.id,
        created_at=now,
        last_activity_at=now,
        expires_at=now + timedelta(minutes=settings.session_inactivity_minutes),
        revoked_at=None,
    )
    db.add(user_session)
    db.flush()
    token = create_access_token(user.id, session_id, user.role)
    return token, user_session


def revoke_all_user_sessions(db: Session, user_id: int) -> None:
    now = now_utc()
    active_sessions = db.scalars(
        select(UserSession).where(
            UserSession.user_id == user_id,
            UserSession.revoked_at.is_(None),
        )
    ).all()
    for sess in active_sessions:
        sess.revoked_at = now


def send_reset_email(to_email: str, reset_url: str) -> bool:
    """Envía correo SMTP si SMTP_HOST está configurado; caso contrario retorna False."""
    if not settings.smtp_host:
        logger.info("SMTP no configurado. Enlace de recuperación generado para %s: %s", to_email, reset_url)
        return False

    msg = EmailMessage()
    msg["Subject"] = "Recuperación de contraseña - Sistema de Pensión"
    msg["From"] = settings.smtp_from
    msg["To"] = to_email
    msg.set_content(
        "Hemos recibido una solicitud para restablecer su contraseña.\n\n"
        f"Ingrese al siguiente enlace (válido por {settings.reset_token_expire_minutes} minutos):\n"
        f"{reset_url}\n\n"
        "Si usted no solicitó este cambio, puede ignorar este mensaje."
    )
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
            smtp.ehlo()
            if settings.smtp_port == 587:
                smtp.starttls()
            if settings.smtp_user and settings.smtp_pass:
                smtp.login(settings.smtp_user, settings.smtp_pass)
            smtp.send_message(msg)
        return True
    except Exception as exc:
        logger.warning("Error enviando correo SMTP de recuperación: %s", exc)
        return False


def get_current_auth_context(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> AuthContext:
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise AppException(401, "Se requiere autenticación para acceder a este recurso", code="UNAUTHORIZED")

    token = credentials.credentials
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
        user_id = int(payload["sub"])
        session_id = str(payload["sid"])
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError, KeyError, ValueError):
        raise AppException(401, "Token inválido o sesión expirada", code="SESSION_EXPIRED")

    user_session = db.get(UserSession, session_id)
    now = now_utc()
    if user_session is None or user_session.user_id != user_id:
        raise AppException(401, "Sesión no válida o expirada", code="SESSION_EXPIRED")
    if user_session.revoked_at is not None:
        raise AppException(401, "La sesión ha sido cerrada", code="SESSION_EXPIRED")
    expires_at = ensure_utc(user_session.expires_at)
    if expires_at is None or now > expires_at:
        raise AppException(401, "Su sesión ha expirado por inactividad", code="SESSION_EXPIRED")

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise AppException(401, "Usuario inactivo o inexistente", code="UNAUTHORIZED")

    # Renovación deslizante de inactividad (RF-02)
    user_session.last_activity_at = now
    user_session.expires_at = now + timedelta(minutes=settings.session_inactivity_minutes)
    db.commit()

    return AuthContext(user=user, session=user_session)


def get_current_user(auth: AuthContext = Depends(get_current_auth_context)) -> User:
    return auth.user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise AppException(
            403,
            "No tiene permisos de administrador para realizar esta acción",
            code="FORBIDDEN",
        )
    return user

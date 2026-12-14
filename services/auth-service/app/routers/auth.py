"""Public and authenticated identity routes (/api/auth/*)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import AuthContext, get_client_ip, get_current_auth_context, get_current_user
from app.models import User
from app.schemas import (
    AuthTokenResponse,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    ResetPasswordRequest,
    UserOut,
)
from app.services.auth_service import AuthDomainService

router = APIRouter(prefix="/api/auth", tags=["Autenticación"])


@router.post(
    "/register",
    response_model=AuthTokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registro público de comprador (RF-01, RF-07)",
)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> AuthTokenResponse:
    return AuthDomainService.register_buyer(db, payload, ip_address=get_client_ip(request))


@router.post(
    "/login",
    response_model=AuthTokenResponse,
    summary="Inicio de sesión con bloqueo tras 5 intentos fallidos (RF-01, RF-06)",
)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> AuthTokenResponse:
    return AuthDomainService.login(db, payload, ip_address=get_client_ip(request))


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Cierre de sesión con revocación real del JWT (RF-02)",
)
def logout(
    request: Request,
    auth_ctx: AuthContext = Depends(get_current_auth_context),
    db: Session = Depends(get_db),
) -> MessageResponse:
    AuthDomainService.logout(
        db,
        user=auth_ctx.user,
        jti=auth_ctx.jti,
        ip_address=get_client_ip(request),
    )
    return MessageResponse(detail="Sesión cerrada correctamente")


@router.get(
    "/me",
    response_model=UserOut,
    summary="Obtener perfil del usuario autenticado (RF-01, RF-04)",
)
def get_me(current_user: User = Depends(get_current_user)) -> UserOut:
    return UserOut.model_validate(current_user)


@router.post(
    "/forgot-password",
    response_model=ForgotPasswordResponse,
    summary="Solicitar token temporal de recuperación de contraseña (RF-03)",
)
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> ForgotPasswordResponse:
    return AuthDomainService.request_password_reset(db, payload, ip_address=get_client_ip(request))


@router.post(
    "/reset-password",
    response_model=MessageResponse,
    summary="Restablecer contraseña con token de un solo uso (RF-03)",
)
def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    AuthDomainService.reset_password(db, payload, ip_address=get_client_ip(request))
    return MessageResponse(
        detail="Contraseña restablecida correctamente. Todas las sesiones anteriores fueron cerradas."
    )

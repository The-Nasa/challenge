from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import AppException, settings
from app.database import SessionLocal, engine, get_sqlite_db_path, init_db
from app.models import BusinessSettings, User
from app.routers import (
    audit,
    auth,
    backups,
    business,
    clients,
    dashboard,
    deliveries,
    health,
    menus,
    notifications,
    payments,
    plans,
    reports,
    subscriptions,
    users,
)
from app.security import hash_password
from app.utils.backup import backup_scheduler_loop
from app.utils.time_utils import now_utc

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("pension.main")


def seed_initial_data(db: Session) -> None:
    """Seed inicial idempotente: crea admin por defecto y configuración de negocio."""
    now = now_utc()

    biz = db.get(BusinessSettings, 1)
    if biz is None:
        db.add(
            BusinessSettings(
                id=1,
                business_name="Mi Pensión de Comidas",
                ruc=None,
                logo_path=None,
                phone="",
                address="",
                default_non_delivery_policy="reponer",
                updated_at=now,
            )
        )

    users_count = int(db.scalar(select(func.count(User.id))) or 0)
    if users_count == 0:
        db.add(
            User(
                full_name=settings.seed_admin_name,
                email=settings.seed_admin_email,
                password_hash=hash_password(settings.seed_admin_password),
                role="admin",
                is_active=True,
                failed_login_attempts=0,
                locked_until=None,
                created_at=now,
                updated_at=now,
            )
        )
        logger.info("Usuario administrador inicial creado: %s", settings.seed_admin_email)

    db.commit()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        seed_initial_data(db)
    finally:
        db.close()

    backup_task: asyncio.Task | None = None
    if settings.backup_enabled:
        backup_task = asyncio.create_task(backup_scheduler_loop(get_sqlite_db_path))

    try:
        yield
    finally:
        if backup_task is not None:
            backup_task.cancel()
            try:
                await backup_task
            except asyncio.CancelledError:
                pass
        engine.dispose()


app = FastAPI(
    title="Sistema de Gestión de Pensión de Comidas",
    version=settings.app_version,
    lifespan=lifespan,
)

app.add_middleware(GZipMiddleware, minimum_size=1000)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response


@app.exception_handler(AppException)
async def app_exception_handler(_request: Request, exc: AppException):
    payload = {"detail": exc.detail}
    if exc.code:
        payload["code"] = exc.code
    return JSONResponse(status_code=exc.status_code, content=payload)


# Registro de todos los routers API y /health
app.include_router(health.router)
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(clients.router)
app.include_router(plans.router)
app.include_router(subscriptions.router)
app.include_router(payments.router)
app.include_router(menus.router)
app.include_router(deliveries.router)
app.include_router(notifications.router)
app.include_router(dashboard.router)
app.include_router(reports.router)
app.include_router(business.router)
app.include_router(audit.router)
app.include_router(backups.router)


def _resolve_static_dir() -> Path | None:
    if settings.static_dir.exists() and (settings.static_dir / "index.html").exists():
        return settings.static_dir.resolve()
    # Fallback dinámico si frontend/dist se compiló después de importar config
    fallback = (Path(__file__).resolve().parents[2] / "frontend" / "dist").resolve()
    if fallback.exists() and (fallback / "index.html").exists():
        return fallback
    return None


@app.get("/", include_in_schema=False)
def serve_spa_root():
    static_dir = _resolve_static_dir()
    if static_dir is not None:
        return FileResponse(static_dir / "index.html")
    return JSONResponse(
        status_code=200,
        content={"message": "API Sistema de Gestión de Pensión de Comidas activa", "health": "/health"},
    )


@app.get("/{full_path:path}", include_in_schema=False)
def serve_spa_fallback(full_path: str):
    if full_path == "api" or full_path.startswith("api/"):
        return JSONResponse(status_code=404, content={"detail": "Ruta API no encontrada", "code": "NOT_FOUND"})

    static_dir = _resolve_static_dir()
    if static_dir is None:
        return JSONResponse(status_code=404, content={"detail": "Recurso no encontrado", "code": "NOT_FOUND"})

    candidate = (static_dir / full_path).resolve()
    if static_dir in candidate.parents and candidate.is_file():
        return FileResponse(candidate)

    return FileResponse(static_dir / "index.html")

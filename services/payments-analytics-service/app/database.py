"""Database engine, session factory, and idempotent startup seeding for payments_db."""
from __future__ import annotations

from collections.abc import Generator
from datetime import datetime

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import (
    DEFAULT_ADDRESS,
    DEFAULT_BUSINESS_NAME,
    DEFAULT_PHONE,
    DEFAULT_RUC,
    DEFAULT_SUPPORT_EMAIL,
    LIMA_TZ,
    settings,
)


class Base(DeclarativeBase):
    """Declarative base exclusive to payments_db."""


def build_engine(database_url: str) -> Engine:
    """Create SQLAlchemy engine supporting PostgreSQL and in-memory/file SQLite."""
    if database_url.startswith("sqlite"):
        kwargs: dict = {"connect_args": {"check_same_thread": False}}
        if database_url in ("sqlite://", "sqlite:///:memory:"):
            kwargs["poolclass"] = StaticPool
        return create_engine(database_url, **kwargs)
    return create_engine(database_url, pool_pre_ping=True)


engine = build_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """Yield an isolated SQLAlchemy session for payments_db."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database_connection(db_engine: Engine | None = None) -> bool:
    """Verify live connectivity to payments_db via SELECT 1."""
    target = db_engine or engine
    with target.connect() as conn:
        conn.execute(text("SELECT 1"))
    return True


def init_db(db_engine: Engine | None = None) -> None:
    """Create all payments_db tables and idempotently seed platform_settings singleton."""
    from app.models import PlatformSettings  # local import avoids circular dependency

    target = db_engine or engine
    Base.metadata.create_all(bind=target)
    seed_platform_settings(target, PlatformSettings)


def seed_platform_settings(db_engine: Engine, model_cls: type) -> None:
    """Ensure singleton PlatformSettings row (id=1) exists without overwriting edits."""
    local_session = sessionmaker(bind=db_engine, autocommit=False, autoflush=False)
    with local_session() as db:
        existing = db.get(model_cls, 1)
        if existing is None:
            db.add(
                model_cls(
                    id=1,
                    business_name=DEFAULT_BUSINESS_NAME,
                    ruc=DEFAULT_RUC,
                    logo_url=None,
                    phone=DEFAULT_PHONE,
                    address=DEFAULT_ADDRESS,
                    support_email=DEFAULT_SUPPORT_EMAIL,
                    updated_at=datetime.now(LIMA_TZ),
                )
            )
            db.commit()

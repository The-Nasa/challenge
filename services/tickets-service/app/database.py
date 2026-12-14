"""Database engine, session management, and isolated tickets_db initialization."""
from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings


class Base(DeclarativeBase):
    """Declarative SQLAlchemy base for tickets_db ORM models."""


def build_engine(database_url: str) -> Engine:
    """Create a SQLAlchemy engine supporting PostgreSQL and in-memory SQLite."""
    if database_url.startswith("sqlite"):
        kwargs: dict = {"connect_args": {"check_same_thread": False}}
        if ":memory:" in database_url:
            kwargs["poolclass"] = StaticPool
        return create_engine(database_url, **kwargs)
    return create_engine(database_url, pool_pre_ping=True)


engine = build_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)


def init_db(target_engine: Engine | None = None) -> None:
    """Ensure all tickets_db tables exist."""
    from app import models  # noqa: F401 — register ORM metadata

    Base.metadata.create_all(bind=target_engine or engine)


def get_db() -> Generator[Session, None, None]:
    """Yield an isolated database session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

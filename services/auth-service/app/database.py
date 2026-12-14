"""SQLAlchemy 2.x database engine and session management for auth_db."""
from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings


class Base(DeclarativeBase):
    """Declarative base for auth-service ORM models."""


def normalize_database_url(url: str) -> str:
    """Normalize PostgreSQL URLs to use psycopg v3 driver when unspecified."""
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


def build_engine(database_url: str) -> Engine:
    """Create a SQLAlchemy engine supporting PostgreSQL and SQLite (:memory: StaticPool)."""
    normalized_url = normalize_database_url(database_url)
    if normalized_url.startswith("sqlite"):
        kwargs: dict = {"connect_args": {"check_same_thread": False}}
        if normalized_url in {"sqlite://", "sqlite:///:memory:"} or ":memory:" in normalized_url:
            kwargs["poolclass"] = StaticPool
        created_engine = create_engine(normalized_url, **kwargs)

        @event.listens_for(created_engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        return created_engine

    return create_engine(normalized_url, pool_pre_ping=True)


engine: Engine = build_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)


def init_db(target_engine: Engine | None = None) -> None:
    """Create all auth_db tables if they do not exist."""
    import app.models  # noqa: F401  Ensure ORM metadata is registered

    Base.metadata.create_all(bind=target_engine or engine)


def check_db_connectivity(db: Session) -> bool:
    """Verify isolated database connectivity with SELECT 1."""
    db.execute(text("SELECT 1"))
    return True


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped SQLAlchemy session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

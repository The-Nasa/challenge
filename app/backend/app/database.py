from __future__ import annotations

from pathlib import Path
from typing import Generator

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    """Clase base declarativa SQLAlchemy 2.x."""


def _configure_sqlite_connection(dbapi_connection, _connection_record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA synchronous=NORMAL")
    cursor.execute("PRAGMA busy_timeout=5000")
    cursor.close()


def create_app_engine(database_url: str | None = None) -> Engine:
    url_str = database_url or settings.database_url
    url_obj = make_url(url_str)
    if url_obj.drivername.startswith("sqlite") and url_obj.database and url_obj.database != ":memory:":
        Path(url_obj.database).parent.mkdir(parents=True, exist_ok=True)

    connect_args = {"check_same_thread": False} if url_obj.drivername.startswith("sqlite") else {}
    eng = create_engine(url_str, connect_args=connect_args, future=True)
    if url_obj.drivername.startswith("sqlite"):
        event.listen(eng, "connect", _configure_sqlite_connection)
    return eng


engine = create_app_engine()
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False, class_=Session)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db(bind_engine: Engine | None = None) -> None:
    """Crea directorios de datos y todas las tablas ORM."""
    settings.ensure_directories()
    # Importar modelos para registrar metadata
    import app.models  # noqa: F401

    target_engine = bind_engine or engine
    Base.metadata.create_all(bind=target_engine)


def get_sqlite_db_path(db: Session | None = None) -> Path | None:
    """Obtiene la ruta física del archivo SQLite activo."""
    url_obj = db.get_bind().url if db is not None else make_url(settings.database_url)
    if not url_obj.drivername.startswith("sqlite") or not url_obj.database or url_obj.database == ":memory:":
        return None
    return Path(url_obj.database)

"""Timezone and datetime helpers (UTC storage + America/Lima presentation)."""
from __future__ import annotations

from datetime import date, datetime, time, timezone
from zoneinfo import ZoneInfo

LIMA_TZ_NAME = "America/Lima"
LIMA_TZ = ZoneInfo(LIMA_TZ_NAME)
PERU_DATETIME_FORMAT = "%d/%m/%Y %H:%M:%S"


def utc_now() -> datetime:
    """Return current timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def ensure_utc(dt: datetime | None) -> datetime | None:
    """Normalize naive or aware datetimes to timezone-aware UTC (handles SQLite)."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def lima_now() -> datetime:
    """Return current datetime in America/Lima timezone."""
    return datetime.now(LIMA_TZ)


def format_lima_timestamp(dt: datetime | None = None) -> str:
    """Format a datetime as dd/mm/yyyy HH:MM:SS in America/Lima."""
    target = ensure_utc(dt).astimezone(LIMA_TZ) if dt is not None else lima_now()
    return target.strftime(PERU_DATETIME_FORMAT)


def lima_date_start_utc(value: date) -> datetime:
    """Convert start of a Peru calendar day (00:00:00 America/Lima) to UTC."""
    return datetime.combine(value, time.min, tzinfo=LIMA_TZ).astimezone(timezone.utc)


def lima_date_end_utc(value: date) -> datetime:
    """Convert end of a Peru calendar day (23:59:59.999999 America/Lima) to UTC."""
    return datetime.combine(value, time.max, tzinfo=LIMA_TZ).astimezone(timezone.utc)

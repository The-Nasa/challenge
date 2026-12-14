"""Timezone and date formatting utilities locked to America/Lima."""
from __future__ import annotations

from datetime import date, datetime, time

from app.config import LIMA_TZ


def now_lima() -> datetime:
    """Return current timezone-aware datetime in America/Lima."""
    return datetime.now(LIMA_TZ)


def to_lima_tz(value: datetime) -> datetime:
    """Normalize a naive or aware datetime into America/Lima."""
    if value.tzinfo is None:
        return value.replace(tzinfo=LIMA_TZ)
    return value.astimezone(LIMA_TZ)


def format_peru_datetime(value: datetime) -> str:
    """Format datetime as dd/mm/yyyy HH:MM:SS in America/Lima."""
    return to_lima_tz(value).strftime("%d/%m/%Y %H:%M:%S")


def day_start_lima(day: date) -> datetime:
    """Return 00:00:00 America/Lima for the given date."""
    return datetime.combine(day, time.min, tzinfo=LIMA_TZ)


def day_end_lima(day: date) -> datetime:
    """Return 23:59:59.999999 America/Lima for the given date."""
    return datetime.combine(day, time.max, tzinfo=LIMA_TZ)

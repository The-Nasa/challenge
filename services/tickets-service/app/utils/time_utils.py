"""Timezone (America/Lima), dd/mm/yyyy date formatting, and Decimal money helpers."""
from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal, ROUND_HALF_UP

from app.config import LIMA_TZ

TWO_PLACES = Decimal("0.01")


def now_lima() -> datetime:
    """Return the current timezone-aware datetime in America/Lima."""
    return datetime.now(LIMA_TZ)


def to_lima(dt: datetime) -> datetime:
    """Normalize naive (SQLite Lima wall-clock) or aware datetimes to America/Lima."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=LIMA_TZ)
    return dt.astimezone(LIMA_TZ)


def parse_iso_to_lima(raw: str | datetime) -> datetime:
    """Parse an ISO-8601 datetime string or datetime instance into America/Lima."""
    if isinstance(raw, datetime):
        return to_lima(raw)
    cleaned = raw.strip()
    if cleaned.endswith("Z"):
        cleaned = cleaned[:-1] + "+00:00"
    parsed = datetime.fromisoformat(cleaned)
    return to_lima(parsed)


def format_ddmmyyyy(dt: datetime | date) -> str:
    """Format a date/datetime as dd/mm/yyyy in America/Lima."""
    if isinstance(dt, datetime):
        return to_lima(dt).strftime("%d/%m/%Y")
    return dt.strftime("%d/%m/%Y")


def format_ddmmyyyy_hm(dt: datetime) -> str:
    """Format a datetime as dd/mm/yyyy HH:MM in America/Lima."""
    return to_lima(dt).strftime("%d/%m/%Y %H:%M")


def format_ddmmyyyy_hms(dt: datetime) -> str:
    """Format a datetime as dd/mm/yyyy HH:MM:SS in America/Lima."""
    return to_lima(dt).strftime("%d/%m/%Y %H:%M:%S")


def date_start_lima(d: date) -> datetime:
    """Return 00:00:00 America/Lima for a calendar date."""
    return datetime.combine(d, time.min, tzinfo=LIMA_TZ)


def date_end_lima(d: date) -> datetime:
    """Return 23:59:59.999999 America/Lima for a calendar date."""
    return datetime.combine(d, time.max, tzinfo=LIMA_TZ)


def quantize_money(value: Decimal | int | float | str) -> Decimal:
    """Round monetary amounts cleanly to 2 decimal places (S/)."""
    return Decimal(str(value)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def format_soles(value: Decimal | int | float | str) -> str:
    """Format monetary amount in Peruvian Soles (S/ 120.00)."""
    return f"S/ {quantize_money(value):.2f}"

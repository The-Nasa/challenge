"""America/Lima date/time helpers, Spanish month labels, and Decimal utilities."""
from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Union

from app.config import CURRENCY_SYMBOL, DECIMAL_QUANT, LIMA_TZ

SPANISH_MONTH_ABBR = (
    "",
    "Ene",
    "Feb",
    "Mar",
    "Abr",
    "May",
    "Jun",
    "Jul",
    "Ago",
    "Sep",
    "Oct",
    "Nov",
    "Dic",
)


def now_lima() -> datetime:
    """Return current timezone-aware datetime in America/Lima."""
    return datetime.now(LIMA_TZ)


def ensure_lima(dt: datetime) -> datetime:
    """Normalize any naive or aware datetime into America/Lima timezone."""
    if dt.tzinfo is None:
        # SQLite strips tzinfo when round-tripping; assume America/Lima if naive
        return dt.replace(tzinfo=LIMA_TZ)
    return dt.astimezone(LIMA_TZ)


def ensure_utc(dt: datetime) -> datetime:
    """Normalize any naive or aware datetime into UTC for reliable comparison."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=LIMA_TZ).astimezone(timezone.utc)
    return dt.astimezone(timezone.utc)


def format_date_pe(dt: Union[datetime, date]) -> str:
    """Format date/datetime as dd/mm/yyyy in America/Lima."""
    if isinstance(dt, datetime):
        dt = ensure_lima(dt)
    return dt.strftime("%d/%m/%Y")


def format_datetime_pe(dt: datetime) -> str:
    """Format datetime as dd/mm/yyyy HH:MM in America/Lima."""
    return ensure_lima(dt).strftime("%d/%m/%Y %H:%M")


def format_datetime_seconds_pe(dt: datetime) -> str:
    """Format datetime as dd/mm/yyyy HH:MM:SS in America/Lima."""
    return ensure_lima(dt).strftime("%d/%m/%Y %H:%M:%S")


def to_decimal(value: Union[Decimal, int, float, str]) -> Decimal:
    """Convert numeric input to exact 2-decimal Decimal using ROUND_HALF_UP."""
    return Decimal(str(value)).quantize(DECIMAL_QUANT, rounding=ROUND_HALF_UP)


def format_soles(value: Union[Decimal, int, float, str]) -> str:
    """Format numeric value as Peruvian Soles (e.g., S/ 120.00)."""
    dec = to_decimal(value)
    return f"{CURRENCY_SYMBOL} {dec:,.2f}"


def last_n_months_lima(n: int = 6, reference: datetime | None = None) -> list[tuple[str, str]]:
    """Return exactly n chronological (YYYY-MM, 'Mes YYYY') tuples ending at reference month."""
    ref = ensure_lima(reference or now_lima())
    total_months = ref.year * 12 + (ref.month - 1)
    result: list[tuple[str, str]] = []
    for offset in range(n - 1, -1, -1):
        m_index = total_months - offset
        year, month0 = divmod(m_index, 12)
        month = month0 + 1
        ym = f"{year:04d}-{month:02d}"
        label = f"{SPANISH_MONTH_ABBR[month]} {year}"
        result.append((ym, label))
    return result

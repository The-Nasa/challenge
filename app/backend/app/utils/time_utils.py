from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Union
from zoneinfo import ZoneInfo

LIMA_TZ = ZoneInfo("America/Lima")
TWO_PLACES = Decimal("0.01")

ALLOWED_WEEKDAYS: dict[str, set[int]] = {
    "lunes_a_viernes": {0, 1, 2, 3, 4},
    "lunes_a_sabado": {0, 1, 2, 3, 4, 5},
}

PLAN_SERVICE_DAYS: dict[tuple[str, str], int] = {
    ("semanal", "lunes_a_viernes"): 5,
    ("semanal", "lunes_a_sabado"): 6,
    ("quincenal", "lunes_a_viernes"): 10,
    ("quincenal", "lunes_a_sabado"): 12,
    ("mensual", "lunes_a_viernes"): 20,
    ("mensual", "lunes_a_sabado"): 24,
}

DAY_NAMES_ES: dict[int, str] = {
    0: "Lunes",
    1: "Martes",
    2: "Miércoles",
    3: "Jueves",
    4: "Viernes",
    5: "Sábado",
    6: "Domingo",
}

MONTH_ABBR_ES: dict[int, str] = {
    1: "Ene",
    2: "Feb",
    3: "Mar",
    4: "Abr",
    5: "May",
    6: "Jun",
    7: "Jul",
    8: "Ago",
    9: "Sep",
    10: "Oct",
    11: "Nov",
    12: "Dic",
}


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def now_lima() -> datetime:
    return datetime.now(LIMA_TZ)


def today_lima() -> date:
    return now_lima().date()


def to_lima(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return ensure_utc(dt).astimezone(LIMA_TZ)


def format_date_pe(d: date | None) -> str:
    if d is None:
        return ""
    return d.strftime("%d/%m/%Y")


def format_datetime_pe(dt: datetime | None, include_seconds: bool = False) -> str:
    if dt is None:
        return ""
    local_dt = to_lima(dt)
    fmt = "%d/%m/%Y %H:%M:%S" if include_seconds else "%d/%m/%Y %H:%M"
    return local_dt.strftime(fmt)


def to_decimal(value: Union[Decimal, int, float, str, None]) -> Decimal:
    if value is None:
        return Decimal("0.00")
    if isinstance(value, Decimal):
        return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    return Decimal(str(value)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def decimal_to_float(value: Union[Decimal, int, float, str, None]) -> float:
    return float(to_decimal(value))


def format_currency_pe(value: Union[Decimal, int, float, str, None]) -> str:
    dec = to_decimal(value)
    return f"S/ {dec:.2f}"


def plan_total_service_days(duration_type: str, service_days: str) -> int:
    key = (duration_type, service_days)
    if key not in PLAN_SERVICE_DAYS:
        raise ValueError(f"Combinación inválida de duración/días: {duration_type}, {service_days}")
    return PLAN_SERVICE_DAYS[key]


def is_service_day(d: date, service_days: str) -> bool:
    allowed = ALLOWED_WEEKDAYS.get(service_days)
    if allowed is None:
        raise ValueError(f"service_days inválido: {service_days}")
    return d.weekday() in allowed


def calculate_end_date(start_date: date, total_service_days: int, service_days: str) -> date:
    if total_service_days <= 0:
        raise ValueError("total_service_days debe ser mayor a 0")
    allowed = ALLOWED_WEEKDAYS.get(service_days)
    if allowed is None:
        raise ValueError(f"service_days inválido: {service_days}")

    counted = 0
    current = start_date
    while True:
        if current.weekday() in allowed:
            counted += 1
            if counted == total_service_days:
                return current
        current += timedelta(days=1)


def add_service_days(base_date: date, n: int, service_days: str) -> date:
    if n <= 0:
        return base_date
    allowed = ALLOWED_WEEKDAYS.get(service_days)
    if allowed is None:
        raise ValueError(f"service_days inválido: {service_days}")

    counted = 0
    current = base_date + timedelta(days=1)
    while True:
        if current.weekday() in allowed:
            counted += 1
            if counted == n:
                return current
        current += timedelta(days=1)


def count_service_days(from_date: date, to_date: date, service_days: str) -> int:
    if to_date < from_date:
        return 0
    allowed = ALLOWED_WEEKDAYS.get(service_days)
    if allowed is None:
        raise ValueError(f"service_days inválido: {service_days}")

    count = 0
    current = from_date
    while current <= to_date:
        if current.weekday() in allowed:
            count += 1
        current += timedelta(days=1)
    return count


def next_service_day(base_date: date, service_days: str) -> date:
    return add_service_days(base_date, 1, service_days)


def week_monday(d: date) -> date:
    return d - timedelta(days=d.weekday())


def last_n_months(reference_date: date, n: int = 6) -> list[tuple[int, int, str, str]]:
    """Retorna lista ordenada ascendente de (year, month, 'YYYY-MM', 'Mes YYYY') para los últimos n meses."""
    result: list[tuple[int, int, str, str]] = []
    year = reference_date.year
    month = reference_date.month
    for _ in range(n):
        ym = f"{year:04d}-{month:02d}"
        label = f"{MONTH_ABBR_ES[month]} {year}"
        result.append((year, month, ym, label))
        month -= 1
        if month == 0:
            month = 12
            year -= 1
    result.reverse()
    return result

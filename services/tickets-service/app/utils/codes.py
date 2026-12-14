"""Cryptographically strong unique code generators for orders and tickets."""
from __future__ import annotations

import secrets
from datetime import datetime

from app.utils.time_utils import now_lima


def generate_order_code(created_at: datetime | None = None) -> str:
    """Generate a human-readable unique order code: ORD-YYYYMMDD-XXXXXX."""
    ts = created_at or now_lima()
    suffix = secrets.token_hex(3).upper()
    return f"ORD-{ts.strftime('%Y%m%d')}-{suffix}"


def generate_ticket_code() -> str:
    """Generate a unique verifiable alphanumeric ticket code: TW-XXXXXXXX-XXXX."""
    part_a = secrets.token_hex(4).upper()
    part_b = secrets.token_hex(2).upper()
    return f"TW-{part_a}-{part_b}"

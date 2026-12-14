"""Structured JSON logging and X-Request-ID correlation context."""
from __future__ import annotations

import json
import logging
from contextvars import ContextVar
from datetime import datetime
from typing import Any

from app.config import LIMA_TZ, settings

request_id_ctx: ContextVar[str] = ContextVar("request_id", default="-")

logger = logging.getLogger(settings.service_name)
logger.setLevel(settings.log_level)
if not logger.handlers:
    _handler = logging.StreamHandler()
    logger.addHandler(_handler)
logger.propagate = False


def get_request_id() -> str:
    return request_id_ctx.get()


def log_json(level: str, event: str, **fields: Any) -> None:
    """Emit a single-line structured JSON log record in America/Lima time."""
    payload = {
        "timestamp": datetime.now(LIMA_TZ).isoformat(),
        "level": level.upper(),
        "service": settings.service_name,
        "request_id": fields.pop("request_id", get_request_id()),
        "event": event,
        **fields,
    }
    log_fn = getattr(logger, level.lower(), logger.info)
    log_fn(json.dumps(payload, ensure_ascii=False, default=str))

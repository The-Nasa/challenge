"""Structured JSON logging and X-Request-ID correlation context."""
from __future__ import annotations

import json
import logging
from contextvars import ContextVar
from datetime import datetime
from typing import Any

from app.config import LIMA_TZ, settings

request_id_ctx: ContextVar[str] = ContextVar("request_id", default="")

logger = logging.getLogger(settings.service_name)
logger.setLevel(settings.log_level)
if not logger.handlers:
    _handler = logging.StreamHandler()
    logger.addHandler(_handler)
logger.propagate = False


def get_request_id() -> str:
    """Return the active X-Request-ID for the current execution context."""
    return request_id_ctx.get()


def log_json(level: str, event: str, **fields: Any) -> None:
    """Emit a single-line JSON log event in America/Lima timezone."""
    payload: dict[str, Any] = {
        "timestamp": datetime.now(LIMA_TZ).isoformat(),
        "level": level.upper(),
        "service": settings.service_name,
        "event": event,
    }
    req_id = fields.pop("request_id", None) or get_request_id()
    if req_id:
        payload["request_id"] = req_id
    payload.update(fields)
    log_fn = getattr(logger, level.lower(), logger.info)
    log_fn(json.dumps(payload, ensure_ascii=False, default=str))

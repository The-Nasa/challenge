"""Structured JSON logging with X-Request-ID propagation."""
from __future__ import annotations

import contextvars
import json
import logging
from datetime import datetime
from typing import Any

from app.config import LIMA_TZ, get_settings

request_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="-")


def _build_logger() -> logging.Logger:
    settings = get_settings()
    logger = logging.getLogger(settings.service_name)
    logger.setLevel(settings.log_level)
    if not logger.handlers:
        handler = logging.StreamHandler()
        logger.addHandler(handler)
    logger.propagate = False
    return logger


_logger = _build_logger()


def log_json(level: str, event: str, **fields: Any) -> None:
    """Emit a single-line JSON log entry in America/Lima timezone."""
    settings = get_settings()
    payload: dict[str, Any] = {
        "timestamp": datetime.now(LIMA_TZ).isoformat(),
        "level": level.upper(),
        "service": settings.service_name,
        "event": event,
        "request_id": fields.pop("request_id", request_id_ctx.get()),
        **fields,
    }
    log_fn = getattr(_logger, level.lower(), _logger.info)
    log_fn(json.dumps(payload, ensure_ascii=False, default=str))

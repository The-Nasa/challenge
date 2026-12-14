"""Structured JSON logging configured with America/Lima timestamps."""
from __future__ import annotations

import json
import logging
from typing import Any

from app.config import settings
from app.utils.time_utils import lima_now


def _build_logger() -> logging.Logger:
    log = logging.getLogger(settings.service_name)
    log.setLevel(settings.log_level)
    if not log.handlers:
        handler = logging.StreamHandler()
        log.addHandler(handler)
    log.propagate = False
    return log


logger = _build_logger()


def log_json(level: str, event: str, **fields: Any) -> None:
    """Emit a single-line structured JSON log record."""
    payload: dict[str, Any] = {
        "timestamp": lima_now().isoformat(),
        "level": level.upper(),
        "service": settings.service_name,
        "event": event,
        **fields,
    }
    log_fn = getattr(logger, level.lower(), logger.info)
    log_fn(json.dumps(payload, ensure_ascii=False, default=str))

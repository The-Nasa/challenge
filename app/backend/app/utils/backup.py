from __future__ import annotations

import asyncio
import logging
import re
import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from app.config import settings
from app.utils.time_utils import LIMA_TZ, now_lima, today_lima

logger = logging.getLogger("pension.backup")

BACKUP_FILENAME_RE = re.compile(r"^pension_backup_\d{8}_\d{6}\.db$")


def _backup_info(path: Path) -> dict:
    stat = path.stat()
    created_dt = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc)
    return {
        "filename": path.name,
        "size_bytes": stat.st_size,
        "created_at": created_dt.isoformat(),
    }


def list_backups(backups_dir: Path | None = None) -> list[dict]:
    target_dir = backups_dir or settings.backups_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    items: list[dict] = []
    for p in target_dir.iterdir():
        if p.is_file() and BACKUP_FILENAME_RE.match(p.name):
            items.append(_backup_info(p))
    items.sort(key=lambda x: x["filename"], reverse=True)
    return items


def has_backup_for_lima_date(backups_dir: Path, target_date: date) -> bool:
    prefix = f"pension_backup_{target_date.strftime('%Y%m%d')}_"
    if not backups_dir.exists():
        return False
    return any(p.is_file() and p.name.startswith(prefix) and p.name.endswith(".db") for p in backups_dir.iterdir())


def purge_old_backups(backups_dir: Path, retention_days: int) -> int:
    if retention_days <= 0 or not backups_dir.exists():
        return 0
    files = sorted(
        [p for p in backups_dir.iterdir() if p.is_file() and BACKUP_FILENAME_RE.match(p.name)],
        key=lambda p: p.name,
        reverse=True,
    )
    removed = 0
    for old_file in files[retention_days:]:
        try:
            old_file.unlink()
            removed += 1
        except OSError:
            logger.warning("No se pudo eliminar backup antiguo: %s", old_file.name)
    return removed


def run_sqlite_backup(
    db_path: Path,
    backups_dir: Path | None = None,
    retention_days: int | None = None,
) -> dict:
    """Ejecuta respaldo en caliente consistente usando sqlite3.Connection.backup()."""
    target_dir = backups_dir or settings.backups_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    keep = settings.backup_retention_days if retention_days is None else retention_days

    ts = now_lima()
    filename = f"pension_backup_{ts.strftime('%Y%m%d_%H%M%S')}.db"
    dest_path = target_dir / filename
    while dest_path.exists():
        ts = ts + timedelta(seconds=1)
        filename = f"pension_backup_{ts.strftime('%Y%m%d_%H%M%S')}.db"
        dest_path = target_dir / filename

    src_conn = sqlite3.connect(str(db_path), timeout=10)
    dst_conn = sqlite3.connect(str(dest_path), timeout=10)
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()

    purge_old_backups(target_dir, keep)
    info = _backup_info(dest_path)
    logger.info("Respaldo SQLite completado: %s (%d bytes)", info["filename"], info["size_bytes"])
    return info


async def backup_scheduler_loop(db_path_getter) -> None:
    """Task en segundo plano que realiza respaldo diario a la hora configurada (America/Lima)."""
    if not settings.backup_enabled:
        logger.info("Scheduler de backups deshabilitado por configuración.")
        return

    try:
        db_path = db_path_getter()
        if db_path and db_path.exists() and not has_backup_for_lima_date(settings.backups_dir, today_lima()):
            await asyncio.to_thread(run_sqlite_backup, db_path, settings.backups_dir, settings.backup_retention_days)
    except Exception as exc:
        logger.exception("Error ejecutando backup inicial: %s", exc)

    while True:
        try:
            now = now_lima()
            next_run = now.replace(
                hour=settings.backup_hour_lima,
                minute=0,
                second=0,
                microsecond=0,
            )
            if next_run <= now:
                next_run = next_run + timedelta(days=1)
            wait_seconds = max(60.0, (next_run - now).total_seconds())
            await asyncio.sleep(wait_seconds)

            db_path = db_path_getter()
            if db_path and db_path.exists():
                await asyncio.to_thread(run_sqlite_backup, db_path, settings.backups_dir, settings.backup_retention_days)
        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.exception("Error en scheduler diario de backup: %s", exc)
            await asyncio.sleep(300)

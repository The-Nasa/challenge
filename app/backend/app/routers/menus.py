from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import DailyMenu, User
from app.schemas import CopyWeekMenuRequest, DailyMenuUpsertRequest
from app.security import get_current_user, require_admin
from app.services.audit_service import get_or_create_business_settings
from app.utils.time_utils import DAY_NAMES_ES, format_date_pe, now_utc, today_lima, week_monday
from app.utils.whatsapp import build_whatsapp_menu_share_url

router = APIRouter(tags=["Menú del Día"])


def _serialize_menu(menu: DailyMenu) -> dict:
    return {
        "id": menu.id,
        "menu_date": menu.menu_date.isoformat(),
        "menu_date_formatted": format_date_pe(menu.menu_date),
        "entrada": menu.entrada,
        "plato_fondo": menu.plato_fondo,
        "bebida": menu.bebida,
        "postre": menu.postre,
        "notes": menu.notes,
        "updated_at": menu.updated_at.isoformat() if menu.updated_at else None,
    }


def _build_menu_payload(db: Session, target_date: date) -> dict:
    biz = get_or_create_business_settings(db)
    menu = db.scalar(select(DailyMenu).where(DailyMenu.menu_date == target_date))

    menu_data = None
    wa_url = None
    if menu is not None:
        menu_data = {
            "id": menu.id,
            "entrada": menu.entrada,
            "plato_fondo": menu.plato_fondo,
            "bebida": menu.bebida,
            "postre": menu.postre,
            "notes": menu.notes,
        }
        wa_url = build_whatsapp_menu_share_url(
            business_name=biz.business_name,
            menu_date=target_date,
            entrada=menu.entrada,
            plato_fondo=menu.plato_fondo,
            bebida=menu.bebida,
            postre=menu.postre,
            notes=menu.notes,
            public_url=settings.app_public_url,
        )

    return {
        "business_name": biz.business_name,
        "business_phone": biz.phone,
        "logo_url": "/api/v1/business/logo" if biz.logo_path else None,
        "menu_date": target_date.isoformat(),
        "menu_date_formatted": format_date_pe(target_date),
        "menu": menu_data,
        "whatsapp_share_url": wa_url,
    }


@router.get("/api/v1/public/menu/today")
def public_menu_today(
    target_date: Optional[date] = Query(default=None, alias="date"),
    db: Session = Depends(get_db),
):
    """Vista pública del menú del día sin autenticación (RF-33)."""
    d = target_date or today_lima()
    return _build_menu_payload(db, d)


@router.get("/api/v1/menus/today")
def get_today_menu(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _build_menu_payload(db, today_lima())


@router.get("/api/v1/menus/week")
def get_week_menu(
    week_start: Optional[date] = Query(default=None),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    start = week_monday(week_start or today_lima())
    end = start + timedelta(days=6)
    menus = db.scalars(
        select(DailyMenu).where(DailyMenu.menu_date >= start, DailyMenu.menu_date <= end)
    ).all()
    by_date = {m.menu_date: m for m in menus}

    days = []
    for offset in range(7):
        d = start + timedelta(days=offset)
        m = by_date.get(d)
        days.append(
            {
                "menu_date": d.isoformat(),
                "menu_date_formatted": format_date_pe(d),
                "day_name_es": DAY_NAMES_ES[d.weekday()],
                "menu": _serialize_menu(m) if m else None,
            }
        )

    return {
        "week_start": start.isoformat(),
        "week_end": end.isoformat(),
        "days": days,
    }


@router.post("/api/v1/menus/copy-week")
def copy_week_menu(
    req: CopyWeekMenuRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Copia el menú de una semana origen a una semana destino (RF-32)."""
    src_start = req.source_week_start
    dst_start = req.target_week_start
    src_end = src_start + timedelta(days=6)

    source_menus = db.scalars(
        select(DailyMenu).where(DailyMenu.menu_date >= src_start, DailyMenu.menu_date <= src_end)
    ).all()

    now = now_utc()
    copied_count = 0
    for sm in source_menus:
        offset = (sm.menu_date - src_start).days
        target_date = dst_start + timedelta(days=offset)
        existing = db.scalar(select(DailyMenu).where(DailyMenu.menu_date == target_date))
        if existing is not None:
            if not req.overwrite:
                continue
            existing.entrada = sm.entrada
            existing.plato_fondo = sm.plato_fondo
            existing.bebida = sm.bebida
            existing.postre = sm.postre
            existing.notes = sm.notes
            existing.created_by = admin.id
            existing.updated_at = now
        else:
            db.add(
                DailyMenu(
                    menu_date=target_date,
                    entrada=sm.entrada,
                    plato_fondo=sm.plato_fondo,
                    bebida=sm.bebida,
                    postre=sm.postre,
                    notes=sm.notes,
                    created_by=admin.id,
                    created_at=now,
                    updated_at=now,
                )
            )
        copied_count += 1

    db.commit()

    # Retornar los 7 días de la semana destino
    dst_end = dst_start + timedelta(days=6)
    target_menus = db.scalars(
        select(DailyMenu).where(DailyMenu.menu_date >= dst_start, DailyMenu.menu_date <= dst_end)
    ).all()
    by_date = {m.menu_date: m for m in target_menus}
    days = []
    for offset in range(7):
        d = dst_start + timedelta(days=offset)
        m = by_date.get(d)
        days.append(
            {
                "menu_date": d.isoformat(),
                "menu_date_formatted": format_date_pe(d),
                "day_name_es": DAY_NAMES_ES[d.weekday()],
                "menu": _serialize_menu(m) if m else None,
            }
        )

    return {"copied_count": copied_count, "days": days}


@router.put("/api/v1/menus/{menu_date}")
def upsert_daily_menu(
    menu_date: date,
    req: DailyMenuUpsertRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    now = now_utc()
    menu = db.scalar(select(DailyMenu).where(DailyMenu.menu_date == menu_date))
    if menu is None:
        menu = DailyMenu(
            menu_date=menu_date,
            entrada=req.entrada,
            plato_fondo=req.plato_fondo,
            bebida=req.bebida,
            postre=req.postre,
            notes=req.notes,
            created_by=admin.id,
            created_at=now,
            updated_at=now,
        )
        db.add(menu)
    else:
        menu.entrada = req.entrada
        menu.plato_fondo = req.plato_fondo
        menu.bebida = req.bebida
        menu.postre = req.postre
        menu.notes = req.notes
        menu.created_by = admin.id
        menu.updated_at = now

    db.commit()
    db.refresh(menu)
    return _serialize_menu(menu)

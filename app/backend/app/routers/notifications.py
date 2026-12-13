from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Client, Subscription, User
from app.security import require_admin
from app.services.audit_service import get_or_create_business_settings
from app.services.subscription_service import (
    calculate_pending_balance,
    get_latest_non_cancelled_subscription,
    sync_subscription_statuses,
)
from app.utils.time_utils import decimal_to_float, format_date_pe, today_lima
from app.utils.whatsapp import build_whatsapp_collection_url, build_whatsapp_renewal_url

router = APIRouter(prefix="/api/v1/notifications", tags=["Notificaciones"])


@router.get("")
def get_notifications(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    today = today_lima()
    sync_subscription_statuses(db, today)
    biz = get_or_create_business_settings(db)

    active_clients = db.scalars(select(Client).where(Client.is_active.is_(True))).all()

    expiring_soon: list[dict] = []
    expired: list[dict] = []

    for client in active_clients:
        sub = get_latest_non_cancelled_subscription(db, client.id)
        if sub is None:
            continue

        if sub.status == "por_vencer":
            days_remaining = max(0, (sub.end_date - today).days)
            wa_renewal = build_whatsapp_renewal_url(
                phone=client.phone,
                client_name=client.full_name,
                business_name=biz.business_name,
                plan_name=sub.plan_name_snapshot,
                end_date=sub.end_date,
                is_expired=False,
            )
            expiring_soon.append(
                {
                    "subscription_id": sub.id,
                    "client_id": client.id,
                    "client_name": client.full_name,
                    "client_phone": client.phone,
                    "plan_name": sub.plan_name_snapshot,
                    "end_date": sub.end_date.isoformat(),
                    "end_date_formatted": format_date_pe(sub.end_date),
                    "days_remaining": days_remaining,
                    "whatsapp_renewal_url": wa_renewal,
                }
            )
        elif sub.status == "vencida":
            days_overdue = max(1, (today - sub.end_date).days)
            pending = calculate_pending_balance(db, sub)
            wa_collection = build_whatsapp_collection_url(
                phone=client.phone,
                client_name=client.full_name,
                business_name=biz.business_name,
                pending_balance=pending,
                plan_name=sub.plan_name_snapshot,
                end_date=sub.end_date,
                days_overdue=days_overdue,
            )
            wa_renewal = build_whatsapp_renewal_url(
                phone=client.phone,
                client_name=client.full_name,
                business_name=biz.business_name,
                plan_name=sub.plan_name_snapshot,
                end_date=sub.end_date,
                is_expired=True,
            )
            expired.append(
                {
                    "subscription_id": sub.id,
                    "client_id": client.id,
                    "client_name": client.full_name,
                    "client_phone": client.phone,
                    "plan_name": sub.plan_name_snapshot,
                    "end_date": sub.end_date.isoformat(),
                    "end_date_formatted": format_date_pe(sub.end_date),
                    "days_overdue": days_overdue,
                    "pending_balance": decimal_to_float(pending),
                    "whatsapp_collection_url": wa_collection,
                    "whatsapp_renewal_url": wa_renewal,
                }
            )

    expiring_soon.sort(key=lambda x: (x["days_remaining"], x["client_name"]))
    expired.sort(key=lambda x: (-x["days_overdue"], x["client_name"]))

    return {
        "expiring_count": len(expiring_soon),
        "expired_count": len(expired),
        "total_alerts": len(expiring_soon) + len(expired),
        "expiring_soon": expiring_soon,
        "expired": expired,
    }

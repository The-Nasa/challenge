from __future__ import annotations

from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Client, Payment, Subscription, User
from app.security import require_admin
from app.services.delivery_service import get_daily_deliveries
from app.services.payment_service import list_morosos
from app.services.subscription_service import get_client_derived_status, sync_subscription_statuses
from app.utils.time_utils import decimal_to_float, last_n_months, to_decimal, today_lima

router = APIRouter(prefix="/api/v1/dashboard", tags=["Dashboard"])


@router.get("")
def get_dashboard(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Métricas KPI y gráfico de ingresos de los últimos 6 meses (RF-43, RF-44)."""
    today = today_lima()
    sync_subscription_statuses(db, today)

    months = last_n_months(today, 6)
    first_year, first_month, _, _ = months[0]
    range_start = date(first_year, first_month, 1)

    valid_cash_payments = db.scalars(
        select(Payment).where(
            Payment.is_voided.is_(False),
            Payment.is_internal.is_(False),
            Payment.payment_date >= range_start,
        )
    ).all()

    monthly_totals: dict[str, Decimal] = {ym: Decimal("0.00") for _, _, ym, _ in months}
    current_ym = f"{today.year:04d}-{today.month:02d}"

    for p in valid_cash_payments:
        p_ym = f"{p.payment_date.year:04d}-{p.payment_date.month:02d}"
        if p_ym in monthly_totals:
            monthly_totals[p_ym] = to_decimal(monthly_totals[p_ym] + to_decimal(p.amount))

    income_last_6_months = [
        {"month": ym, "label": label, "total": decimal_to_float(monthly_totals[ym])}
        for _, _, ym, label in months
    ]
    monthly_income = decimal_to_float(monthly_totals.get(current_ym, Decimal("0.00")))

    active_clients = db.scalars(select(Client).where(Client.is_active.is_(True))).all()
    active_clients_count = sum(1 for c in active_clients if get_client_derived_status(db, c, today) == "activo")

    expiring_subs = db.scalars(
        select(Subscription)
        .join(Client, Subscription.client_id == Client.id)
        .where(Client.is_active.is_(True), Subscription.status == "por_vencer")
    ).all()
    expiring_subscriptions_count = len(expiring_subs)

    morosos_count = len(list_morosos(db, today))
    today_deliveries = get_daily_deliveries(db, target_date=today, today_ref=today)["summary"]

    return {
        "monthly_income": monthly_income,
        "active_clients_count": active_clients_count,
        "expiring_subscriptions_count": expiring_subscriptions_count,
        "morosos_count": morosos_count,
        "today_deliveries": today_deliveries,
        "income_last_6_months": income_last_6_months,
    }

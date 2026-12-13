from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Body, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import AppException
from app.database import get_db
from app.models import Subscription, User
from app.schemas import (
    SubscriptionCancelRequest,
    SubscriptionChangePlanRequest,
    SubscriptionCreateRequest,
    SubscriptionRenewRequest,
    SubscriptionSuspendRequest,
)
from app.security import require_admin
from app.services.subscription_service import (
    cancel_subscription,
    change_subscription_plan,
    create_subscription,
    renew_subscription,
    serialize_subscription,
    suspend_subscription,
    sync_subscription_statuses,
)
from app.utils.time_utils import today_lima

router = APIRouter(prefix="/api/v1/subscriptions", tags=["Suscripciones"])


@router.get("")
def list_subscriptions(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    client_id: Optional[int] = Query(default=None),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    today = today_lima()
    sync_subscription_statuses(db, today)

    stmt = select(Subscription)
    if status_filter and status_filter.strip() and status_filter.strip().lower() != "todos":
        stmt = stmt.where(Subscription.status == status_filter.strip().lower())
    if client_id is not None:
        stmt = stmt.where(Subscription.client_id == client_id)

    stmt = stmt.order_by(Subscription.id.desc())
    subs = db.scalars(stmt).all()
    return [serialize_subscription(db, s, today) for s in subs]


@router.post("", status_code=status.HTTP_201_CREATED)
def api_create_subscription(
    req: SubscriptionCreateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return create_subscription(db, req, admin)


@router.get("/{subscription_id}")
def get_subscription(
    subscription_id: int,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    today = today_lima()
    sync_subscription_statuses(db, today)

    sub = db.get(Subscription, subscription_id)
    if sub is None:
        raise AppException(404, "Suscripción no encontrada", code="SUBSCRIPTION_NOT_FOUND")

    return serialize_subscription(db, sub, today, include_payments=True)


@router.post("/{subscription_id}/suspend")
def api_suspend_subscription(
    subscription_id: int,
    req: SubscriptionSuspendRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return suspend_subscription(db, subscription_id, req, admin)


@router.post("/{subscription_id}/renew", status_code=status.HTTP_201_CREATED)
def api_renew_subscription(
    subscription_id: int,
    req: Optional[SubscriptionRenewRequest] = Body(default=None),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return renew_subscription(db, subscription_id, req, admin)


@router.post("/{subscription_id}/change-plan")
def api_change_subscription_plan(
    subscription_id: int,
    req: SubscriptionChangePlanRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return change_subscription_plan(db, subscription_id, req.new_plan_id, admin)


@router.post("/{subscription_id}/cancel")
def api_cancel_subscription(
    subscription_id: int,
    req: Optional[SubscriptionCancelRequest] = Body(default=None),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    reason = req.reason if req else "Cancelación solicitada"
    return cancel_subscription(db, subscription_id, reason, admin)

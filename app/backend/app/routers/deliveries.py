from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas import DeliveryReorderRequest, DeliveryUpdateRequest
from app.security import get_current_user
from app.services.delivery_service import (
    get_daily_deliveries,
    list_delivery_history,
    reorder_deliveries,
    update_delivery,
)

router = APIRouter(prefix="/api/v1/deliveries", tags=["Entregas"])


@router.get("/daily")
def api_get_daily_deliveries(
    target_date: Optional[date] = Query(default=None, alias="date"),
    zone: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_daily_deliveries(db, target_date=target_date, zone=zone, status=status)


@router.patch("/reorder")
def api_reorder_deliveries(
    req: DeliveryReorderRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return reorder_deliveries(db, req.items, user)


@router.patch("/{delivery_id}")
def api_update_delivery(
    delivery_id: int,
    req: DeliveryUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return update_delivery(db, delivery_id, req, user)


@router.get("")
def api_list_deliveries(
    client_id: Optional[int] = Query(default=None),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    status: Optional[str] = Query(default=None),
    zone: Optional[str] = Query(default=None),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return list_delivery_history(
        db,
        client_id=client_id,
        date_from=date_from,
        date_to=date_to,
        status=status,
        zone=zone,
    )

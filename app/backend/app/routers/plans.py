from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import AppException
from app.database import get_db
from app.models import Plan, User
from app.schemas import PlanCreateRequest, PlanUpdateRequest, StatusToggleRequest
from app.security import get_current_user, require_admin
from app.services.audit_service import record_audit
from app.utils.time_utils import decimal_to_float, now_utc, plan_total_service_days, to_decimal

router = APIRouter(prefix="/api/v1/plans", tags=["Planes"])


def _serialize_plan(plan: Plan) -> dict:
    return {
        "id": plan.id,
        "name": plan.name,
        "description": plan.description,
        "price": decimal_to_float(plan.price),
        "duration_type": plan.duration_type,
        "service_days": plan.service_days,
        "included_meals": plan.included_meals,
        "total_service_days": plan_total_service_days(plan.duration_type, plan.service_days),
        "is_active": plan.is_active,
        "created_at": plan.created_at.isoformat() if plan.created_at else None,
        "updated_at": plan.updated_at.isoformat() if plan.updated_at else None,
    }


@router.get("")
def list_plans(
    active_only: bool = Query(default=False),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Plan)
    if active_only:
        stmt = stmt.where(Plan.is_active.is_(True))
    stmt = stmt.order_by(Plan.id.asc())
    plans = db.scalars(stmt).all()
    return [_serialize_plan(p) for p in plans]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_plan(
    req: PlanCreateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    exists = db.scalar(select(Plan).where(Plan.name.ilike(req.name)))
    if exists is not None:
        raise AppException(409, "Ya existe un plan con ese nombre", code="DUPLICATE_PLAN_NAME")

    now = now_utc()
    plan = Plan(
        name=req.name,
        description=req.description,
        price=to_decimal(req.price),
        duration_type=req.duration_type,
        service_days=req.service_days,
        included_meals=req.included_meals,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    db.add(plan)
    db.flush()
    record_audit(
        db=db,
        entity_type="plan",
        entity_id=plan.id,
        action="CREATE",
        user=admin,
        details={"name": plan.name, "price": str(plan.price), "duration_type": plan.duration_type, "service_days": plan.service_days},
    )
    db.commit()
    db.refresh(plan)
    return _serialize_plan(plan)


@router.put("/{plan_id}")
def update_plan(
    plan_id: int,
    req: PlanUpdateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """RF-14: actualiza solo la tabla plans, sin modificar agreed_price de suscripciones existentes."""
    plan = db.get(Plan, plan_id)
    if plan is None:
        raise AppException(404, "Plan no encontrado", code="PLAN_NOT_FOUND")

    if req.name is not None:
        new_name = req.name.strip()
        dup = db.scalar(select(Plan).where(Plan.name.ilike(new_name), Plan.id != plan.id))
        if dup is not None:
            raise AppException(409, "Ya existe otro plan con ese nombre", code="DUPLICATE_PLAN_NAME")
        plan.name = new_name

    old_price = str(plan.price)
    if req.description is not None:
        plan.description = req.description.strip()
    if req.price is not None:
        plan.price = to_decimal(req.price)
    if req.duration_type is not None:
        plan.duration_type = req.duration_type
    if req.service_days is not None:
        plan.service_days = req.service_days
    if req.included_meals is not None:
        plan.included_meals = req.included_meals.strip()

    plan.updated_at = now_utc()
    record_audit(
        db=db,
        entity_type="plan",
        entity_id=plan.id,
        action="UPDATE",
        user=admin,
        details={"name": plan.name, "old_price": old_price, "new_price": str(plan.price)},
    )
    db.commit()
    db.refresh(plan)
    return _serialize_plan(plan)


@router.patch("/{plan_id}/status")
def toggle_plan_status(
    plan_id: int,
    req: StatusToggleRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    plan = db.get(Plan, plan_id)
    if plan is None:
        raise AppException(404, "Plan no encontrado", code="PLAN_NOT_FOUND")

    plan.is_active = req.is_active
    plan.updated_at = now_utc()
    record_audit(
        db=db,
        entity_type="plan",
        entity_id=plan.id,
        action="ACTIVATE" if req.is_active else "DEACTIVATE",
        user=admin,
        details={"name": plan.name, "is_active": req.is_active},
    )
    db.commit()
    db.refresh(plan)
    return _serialize_plan(plan)

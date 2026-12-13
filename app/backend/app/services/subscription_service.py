from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import AppException
from app.models import (
    Client,
    Payment,
    Plan,
    Subscription,
    SubscriptionSuspension,
    User,
)
from app.schemas import (
    SubscriptionCreateRequest,
    SubscriptionRenewRequest,
    SubscriptionSuspendRequest,
)
from app.services.audit_service import record_audit
from app.utils.time_utils import (
    add_service_days,
    calculate_end_date,
    count_service_days,
    decimal_to_float,
    format_date_pe,
    now_utc,
    plan_total_service_days,
    to_decimal,
    today_lima,
)

LIVE_SUBSCRIPTION_STATUSES: tuple[str, ...] = (
    "pendiente_pago",
    "activa",
    "por_vencer",
    "suspendida",
)


def calculate_valid_applied_sum(db: Session, subscription_id: int) -> Decimal:
    """Suma de applied_amount de todos los pagos no anulados de la suscripción (Reglas 3 y 4)."""
    total = db.scalar(
        select(func.coalesce(func.sum(Payment.applied_amount), 0)).where(
            Payment.subscription_id == subscription_id,
            Payment.is_voided.is_(False),
        )
    )
    return to_decimal(total)


def calculate_pending_balance(db: Session, subscription: Subscription) -> Decimal:
    """Regla 3: saldo pendiente = agreed_price - suma(pagos no anulados aplicados)."""
    paid = calculate_valid_applied_sum(db, subscription.id)
    pending = to_decimal(subscription.agreed_price) - paid
    return max(Decimal("0.00"), to_decimal(pending))


def has_active_suspension_on_date(db: Session, subscription_id: int, target_date: date) -> bool:
    exists = db.scalar(
        select(SubscriptionSuspension.id).where(
            SubscriptionSuspension.subscription_id == subscription_id,
            SubscriptionSuspension.start_date <= target_date,
            SubscriptionSuspension.end_date >= target_date,
        ).limit(1)
    )
    return exists is not None


def sync_single_subscription_status(
    db: Session,
    sub: Subscription,
    reference_date: Optional[date] = None,
) -> str:
    """Regla 1: sincroniza estado de una suscripción no terminal."""
    today = reference_date or today_lima()
    if sub.status in ("vencida", "cancelada"):
        return sub.status

    if today > sub.end_date:
        new_status = "vencida"
    elif has_active_suspension_on_date(db, sub.id, today):
        new_status = "suspendida"
    else:
        pending = calculate_pending_balance(db, sub)
        if pending > Decimal("0.00"):
            new_status = "pendiente_pago"
        elif 0 <= (sub.end_date - today).days <= 3:
            new_status = "por_vencer"
        else:
            new_status = "activa"

    if sub.status != new_status:
        sub.status = new_status
        sub.updated_at = now_utc()
    return new_status


def sync_subscription_statuses(db: Session, reference_date: Optional[date] = None) -> None:
    """Regla 1: sincroniza todas las suscripciones vivas contra today_lima."""
    today = reference_date or today_lima()
    live_subs = db.scalars(
        select(Subscription).where(Subscription.status.notin_(("vencida", "cancelada")))
    ).all()
    changed = False
    for sub in live_subs:
        old_status = sub.status
        new_status = sync_single_subscription_status(db, sub, today)
        if new_status != old_status:
            changed = True
    if changed:
        db.commit()


def get_live_subscription(db: Session, client_id: int) -> Optional[Subscription]:
    return db.scalar(
        select(Subscription)
        .where(
            Subscription.client_id == client_id,
            Subscription.status.in_(LIVE_SUBSCRIPTION_STATUSES),
        )
        .order_by(Subscription.id.desc())
        .limit(1)
    )


def get_latest_non_cancelled_subscription(db: Session, client_id: int) -> Optional[Subscription]:
    return db.scalar(
        select(Subscription)
        .where(
            Subscription.client_id == client_id,
            Subscription.status != "cancelada",
        )
        .order_by(Subscription.id.desc())
        .limit(1)
    )


def get_client_moroso_info(
    db: Session,
    client: Client,
    reference_date: Optional[date] = None,
) -> dict[str, Any]:
    """Calcula estado de morosidad, deuda total y días de atraso según DATA_MODEL.md 4.6."""
    today = reference_date or today_lima()
    if not client.is_active:
        return {
            "is_moroso": False,
            "total_pending_debt": Decimal("0.00"),
            "days_overdue": 0,
            "primary_subscription": None,
        }

    non_cancelled_subs = db.scalars(
        select(Subscription)
        .where(
            Subscription.client_id == client.id,
            Subscription.status != "cancelada",
        )
        .order_by(Subscription.id.desc())
    ).all()

    total_debt = Decimal("0.00")
    debt_subs: list[tuple[Subscription, Decimal]] = []
    for sub in non_cancelled_subs:
        pending = calculate_pending_balance(db, sub)
        if pending > Decimal("0.00"):
            total_debt += pending
            debt_subs.append((sub, pending))

    latest_sub = non_cancelled_subs[0] if non_cancelled_subs else None
    latest_is_expired = latest_sub is not None and latest_sub.status == "vencida"

    is_moroso = (total_debt > Decimal("0.00")) or latest_is_expired
    if not is_moroso:
        return {
            "is_moroso": False,
            "total_pending_debt": Decimal("0.00"),
            "days_overdue": 0,
            "primary_subscription": latest_sub,
        }

    days_overdue = 0
    if latest_is_expired and latest_sub is not None:
        days_overdue = max(days_overdue, max(1, (today - latest_sub.end_date).days))

    for sub, _ in debt_subs:
        if sub.status == "vencida":
            days_overdue = max(days_overdue, max(1, (today - sub.end_date).days))
        else:
            days_overdue = max(days_overdue, max(0, (today - sub.start_date).days))

    primary_sub = debt_subs[0][0] if debt_subs else latest_sub
    return {
        "is_moroso": True,
        "total_pending_debt": to_decimal(total_debt),
        "days_overdue": days_overdue,
        "primary_subscription": primary_sub,
    }


def is_client_moroso(db: Session, client: Client, reference_date: Optional[date] = None) -> bool:
    return bool(get_client_moroso_info(db, client, reference_date)["is_moroso"])


def get_client_derived_status(
    db: Session,
    client: Client,
    reference_date: Optional[date] = None,
) -> str:
    if not client.is_active:
        return "inactivo"
    moroso_info = get_client_moroso_info(db, client, reference_date)
    if moroso_info["is_moroso"]:
        return "moroso"
    live_sub = get_live_subscription(db, client.id)
    if live_sub is None:
        return "sin_plan"
    if live_sub.status == "suspendida":
        return "suspendido"
    if live_sub.status in ("activa", "por_vencer"):
        return "activo"
    return "sin_plan"


def create_internal_payment(
    db: Session,
    client: Client,
    subscription: Subscription,
    amount: Decimal,
    method: str,
    payment_date: date,
    notes: str,
    user: Optional[User],
) -> Payment:
    """Registra un pago interno (saldo_a_favor o prorrateo_plan) sin duplicar ingresos de caja."""
    amt = to_decimal(amount)
    payment = Payment(
        receipt_number=f"TMP-{uuid.uuid4().hex[:12]}",
        client_id=client.id,
        subscription_id=subscription.id,
        amount=amt,
        applied_amount=amt,
        credit_generated=Decimal("0.00"),
        payment_date=payment_date,
        method=method,
        is_internal=True,
        operation_number="",
        voucher_path=None,
        notes=notes,
        is_voided=False,
        created_by=user.id if user else None,
        created_at=now_utc(),
    )
    db.add(payment)
    db.flush()
    payment.receipt_number = f"REC-{payment.id:06d}"
    return payment


def _apply_client_credit_to_subscription(
    db: Session,
    client: Client,
    subscription: Subscription,
    payment_date: date,
    user: Optional[User],
    note: str,
) -> Decimal:
    """Aplica automáticamente saldo a favor disponible a una suscripción (RF-29)."""
    available = to_decimal(client.credit_balance)
    pending = calculate_pending_balance(db, subscription)
    if available <= Decimal("0.00") or pending <= Decimal("0.00"):
        return Decimal("0.00")

    credit_to_apply = min(available, pending)
    client.credit_balance = to_decimal(available - credit_to_apply)
    client.updated_at = now_utc()
    create_internal_payment(
        db=db,
        client=client,
        subscription=subscription,
        amount=credit_to_apply,
        method="saldo_a_favor",
        payment_date=payment_date,
        notes=note,
        user=user,
    )
    return credit_to_apply


def serialize_suspension(susp: SubscriptionSuspension) -> dict[str, Any]:
    return {
        "id": susp.id,
        "subscription_id": susp.subscription_id,
        "start_date": susp.start_date.isoformat(),
        "start_date_formatted": format_date_pe(susp.start_date),
        "end_date": susp.end_date.isoformat(),
        "end_date_formatted": format_date_pe(susp.end_date),
        "reason": susp.reason,
        "suspended_service_days": susp.suspended_service_days,
        "previous_end_date": susp.previous_end_date.isoformat(),
        "new_end_date": susp.new_end_date.isoformat(),
        "created_at": susp.created_at.isoformat() if susp.created_at else None,
    }


def serialize_subscription(
    db: Session,
    sub: Subscription,
    reference_date: Optional[date] = None,
    include_payments: bool = False,
) -> dict[str, Any]:
    today = reference_date or today_lima()
    total_paid = calculate_valid_applied_sum(db, sub.id)
    pending_balance = max(Decimal("0.00"), to_decimal(sub.agreed_price) - total_paid)
    days_remaining = max(0, (sub.end_date - today).days) if sub.status not in ("vencida", "cancelada") else 0

    suspensions = db.scalars(
        select(SubscriptionSuspension)
        .where(SubscriptionSuspension.subscription_id == sub.id)
        .order_by(SubscriptionSuspension.start_date.asc())
    ).all()

    client = sub.client or db.get(Client, sub.client_id)

    data: dict[str, Any] = {
        "id": sub.id,
        "client_id": sub.client_id,
        "client_name": client.full_name if client else "",
        "client_dni": client.dni if client else "",
        "plan_id": sub.plan_id,
        "plan_name": sub.plan_name_snapshot,
        "plan_name_snapshot": sub.plan_name_snapshot,
        "duration_type": sub.duration_type_snapshot,
        "service_days": sub.service_days_snapshot,
        "included_meals": sub.included_meals_snapshot,
        "agreed_price": decimal_to_float(sub.agreed_price),
        "total_service_days": sub.total_service_days,
        "start_date": sub.start_date.isoformat(),
        "start_date_formatted": format_date_pe(sub.start_date),
        "end_date": sub.end_date.isoformat(),
        "end_date_formatted": format_date_pe(sub.end_date),
        "status": sub.status,
        "notes": sub.notes,
        "total_paid": decimal_to_float(total_paid),
        "pending_balance": decimal_to_float(pending_balance),
        "days_remaining": days_remaining,
        "suspensions": [serialize_suspension(s) for s in suspensions],
        "created_at": sub.created_at.isoformat() if sub.created_at else None,
        "updated_at": sub.updated_at.isoformat() if sub.updated_at else None,
    }

    if include_payments:
        from app.services.payment_service import serialize_payment

        pays = db.scalars(
            select(Payment)
            .where(Payment.subscription_id == sub.id)
            .order_by(Payment.id.desc())
        ).all()
        data["payments"] = [serialize_payment(p) for p in pays]

    return data


def create_subscription(
    db: Session,
    req: SubscriptionCreateRequest,
    user: User,
    reference_date: Optional[date] = None,
) -> dict[str, Any]:
    """Asigna un plan a un cliente con cálculo automático de end_date y regla RF-21."""
    today = reference_date or today_lima()
    sync_subscription_statuses(db, today)

    client = db.get(Client, req.client_id)
    if client is None:
        raise AppException(404, "Cliente no encontrado", code="CLIENT_NOT_FOUND")
    if not client.is_active:
        raise AppException(400, "No se puede asignar un plan a un cliente inactivo", code="CLIENT_INACTIVE")

    plan = db.get(Plan, req.plan_id)
    if plan is None:
        raise AppException(404, "Plan no encontrado", code="PLAN_NOT_FOUND")
    if not plan.is_active:
        raise AppException(400, "No se puede asignar un plan desactivado", code="PLAN_INACTIVE")

    existing_live = get_live_subscription(db, client.id)
    if existing_live is not None:
        raise AppException(
            409,
            "El cliente ya cuenta con una suscripción activa o pendiente de pago",
            code="ACTIVE_SUBSCRIPTION_EXISTS",
        )

    total_days = plan_total_service_days(plan.duration_type, plan.service_days)
    end_date = calculate_end_date(req.start_date, total_days, plan.service_days)

    sub = Subscription(
        client_id=client.id,
        plan_id=plan.id,
        plan_name_snapshot=plan.name,
        duration_type_snapshot=plan.duration_type,
        service_days_snapshot=plan.service_days,
        included_meals_snapshot=plan.included_meals,
        agreed_price=to_decimal(plan.price),
        total_service_days=total_days,
        start_date=req.start_date,
        end_date=end_date,
        status="pendiente_pago",
        notes=req.notes.strip(),
        created_by=user.id,
        created_at=now_utc(),
        updated_at=now_utc(),
    )
    db.add(sub)
    db.flush()

    credit_applied = Decimal("0.00")
    if req.apply_credit and to_decimal(client.credit_balance) > Decimal("0.00"):
        credit_applied = _apply_client_credit_to_subscription(
            db=db,
            client=client,
            subscription=sub,
            payment_date=today,
            user=user,
            note="Aplicación automática de saldo a favor al asignar plan",
        )

    sync_single_subscription_status(db, sub, today)

    record_audit(
        db=db,
        entity_type="subscription",
        entity_id=sub.id,
        action="CREATE",
        user=user,
        details={
            "client_id": client.id,
            "plan_id": plan.id,
            "plan_name": plan.name,
            "agreed_price": str(sub.agreed_price),
            "start_date": sub.start_date.isoformat(),
            "end_date": sub.end_date.isoformat(),
            "credit_applied": str(credit_applied),
            "status": sub.status,
        },
    )
    db.commit()
    db.refresh(sub)

    serialized = serialize_subscription(db, sub, today)
    serialized["credit_applied"] = decimal_to_float(credit_applied)
    return serialized


def suspend_subscription(
    db: Session,
    subscription_id: int,
    req: SubscriptionSuspendRequest,
    user: User,
    reference_date: Optional[date] = None,
) -> dict[str, Any]:
    """Suspende suscripción temporalmente y extiende vencimiento por días de servicio (RF-18, Regla 6)."""
    today = reference_date or today_lima()
    sync_subscription_statuses(db, today)

    sub = db.get(Subscription, subscription_id)
    if sub is None:
        raise AppException(404, "Suscripción no encontrada", code="SUBSCRIPTION_NOT_FOUND")

    if sub.status in ("pendiente_pago", "vencida", "cancelada"):
        raise AppException(
            400,
            "Solo se pueden suspender suscripciones en estado activa o por vencer",
            code="INVALID_SUBSCRIPTION_STATUS",
        )

    if req.start_date > req.end_date:
        raise AppException(400, "La fecha de inicio de suspensión no puede ser mayor a la fecha de fin", code="INVALID_DATES")
    if req.start_date < sub.start_date or req.start_date > sub.end_date:
        raise AppException(
            400,
            "La fecha de inicio de suspensión debe estar dentro de la vigencia de la suscripción",
            code="INVALID_DATES",
        )

    # Validar solapamiento con suspensiones existentes
    overlapping = db.scalar(
        select(SubscriptionSuspension).where(
            SubscriptionSuspension.subscription_id == sub.id,
            SubscriptionSuspension.start_date <= req.end_date,
            SubscriptionSuspension.end_date >= req.start_date,
        ).limit(1)
    )
    if overlapping is not None:
        raise AppException(
            409,
            "El rango de suspensión se solapa con otra suspensión ya registrada",
            code="SUSPENSION_OVERLAP",
        )

    effective_end = min(req.end_date, sub.end_date)
    suspended_days = count_service_days(req.start_date, effective_end, sub.service_days_snapshot)
    if suspended_days <= 0:
        raise AppException(
            400,
            "El rango seleccionado no incluye días de servicio del plan",
            code="NO_SERVICE_DAYS_IN_RANGE",
        )

    previous_end = sub.end_date
    new_end = add_service_days(previous_end, suspended_days, sub.service_days_snapshot)
    sub.end_date = new_end
    sub.updated_at = now_utc()

    susp = SubscriptionSuspension(
        subscription_id=sub.id,
        start_date=req.start_date,
        end_date=req.end_date,
        reason=req.reason,
        suspended_service_days=suspended_days,
        previous_end_date=previous_end,
        new_end_date=new_end,
        created_by=user.id,
        created_at=now_utc(),
    )
    db.add(susp)
    db.flush()

    sync_single_subscription_status(db, sub, today)

    record_audit(
        db=db,
        entity_type="subscription",
        entity_id=sub.id,
        action="SUSPEND",
        user=user,
        details={
            "suspension_id": susp.id,
            "start_date": req.start_date.isoformat(),
            "end_date": req.end_date.isoformat(),
            "reason": req.reason,
            "suspended_service_days": suspended_days,
            "previous_end_date": previous_end.isoformat(),
            "new_end_date": new_end.isoformat(),
        },
    )
    db.commit()
    db.refresh(sub)
    db.refresh(susp)

    return {
        "subscription": serialize_subscription(db, sub, today),
        "suspension": serialize_suspension(susp),
    }


def renew_subscription(
    db: Session,
    subscription_id: int,
    req: Optional[SubscriptionRenewRequest],
    user: User,
    reference_date: Optional[date] = None,
) -> dict[str, Any]:
    """Renovación con un clic manteniendo el mismo plan y aplicando saldo a favor (RF-19, RF-29)."""
    today = reference_date or today_lima()
    sync_subscription_statuses(db, today)

    source = db.get(Subscription, subscription_id)
    if source is None:
        raise AppException(404, "Suscripción no encontrada", code="SUBSCRIPTION_NOT_FOUND")

    if source.status not in ("vencida", "por_vencer", "cancelada"):
        raise AppException(
            400,
            "Solo se pueden renovar suscripciones en estado vencida, por vencer o cancelada",
            code="INVALID_RENEWAL_STATUS",
        )

    client = db.get(Client, source.client_id)
    if client is None or not client.is_active:
        raise AppException(400, "El cliente no se encuentra activo", code="CLIENT_INACTIVE")

    plan = db.get(Plan, source.plan_id)
    if plan is None or not plan.is_active:
        raise AppException(400, "El plan asociado está desactivado y no puede renovarse", code="PLAN_INACTIVE")

    plan_days = plan_total_service_days(plan.duration_type, plan.service_days)
    apply_credit = True if req is None else req.apply_credit

    if source.status == "por_vencer":
        source_pending = calculate_pending_balance(db, source)
        if source_pending > Decimal("0.00"):
            raise AppException(
                400,
                "Debe cancelar el saldo pendiente de la suscripción actual antes de renovarla anticipadamente",
                code="PENDING_BALANCE_EXISTS",
            )
        carried_days = count_service_days(today, source.end_date, source.service_days_snapshot)
        source.status = "cancelada"
        source.notes = f"{source.notes} | Renovada anticipadamente".strip(" |")
        source.updated_at = now_utc()
        db.flush()

        new_start = today
        new_total_days = plan_days + carried_days
        new_end = add_service_days(source.end_date, plan_days, plan.service_days)
    else:
        existing_live = get_live_subscription(db, client.id)
        if existing_live is not None:
            raise AppException(
                409,
                "El cliente ya tiene una suscripción activa o pendiente de pago",
                code="ACTIVE_SUBSCRIPTION_EXISTS",
            )
        new_start = (req.start_date if req and req.start_date else today)
        new_total_days = plan_days
        new_end = calculate_end_date(new_start, plan_days, plan.service_days)

    new_sub = Subscription(
        client_id=client.id,
        plan_id=plan.id,
        plan_name_snapshot=plan.name,
        duration_type_snapshot=plan.duration_type,
        service_days_snapshot=plan.service_days,
        included_meals_snapshot=plan.included_meals,
        agreed_price=to_decimal(plan.price),
        total_service_days=new_total_days,
        start_date=new_start,
        end_date=new_end,
        status="pendiente_pago",
        notes=f"Renovación de suscripción #{source.id}",
        created_by=user.id,
        created_at=now_utc(),
        updated_at=now_utc(),
    )
    db.add(new_sub)
    db.flush()

    credit_applied = Decimal("0.00")
    if apply_credit and to_decimal(client.credit_balance) > Decimal("0.00"):
        credit_applied = _apply_client_credit_to_subscription(
            db=db,
            client=client,
            subscription=new_sub,
            payment_date=today,
            user=user,
            note=f"Saldo a favor aplicado en renovación de suscripción #{source.id}",
        )

    sync_single_subscription_status(db, new_sub, today)
    pending_balance = calculate_pending_balance(db, new_sub)

    record_audit(
        db=db,
        entity_type="subscription",
        entity_id=new_sub.id,
        action="RENEW",
        user=user,
        details={
            "previous_subscription_id": source.id,
            "plan_id": plan.id,
            "agreed_price": str(new_sub.agreed_price),
            "start_date": new_sub.start_date.isoformat(),
            "end_date": new_sub.end_date.isoformat(),
            "credit_applied": str(credit_applied),
            "pending_balance": str(pending_balance),
            "status": new_sub.status,
        },
    )
    db.commit()
    db.refresh(new_sub)

    return {
        "previous_subscription_id": source.id,
        "subscription": serialize_subscription(db, new_sub, today),
        "credit_applied": decimal_to_float(credit_applied),
        "pending_balance": decimal_to_float(pending_balance),
    }


def change_subscription_plan(
    db: Session,
    subscription_id: int,
    new_plan_id: int,
    user: User,
    reference_date: Optional[date] = None,
) -> dict[str, Any]:
    """Cambio de plan a mitad de periodo con prorrateo exacto (RF-20)."""
    today = reference_date or today_lima()
    sync_subscription_statuses(db, today)

    current = db.get(Subscription, subscription_id)
    if current is None:
        raise AppException(404, "Suscripción no encontrada", code="SUBSCRIPTION_NOT_FOUND")

    if current.status not in ("activa", "por_vencer"):
        raise AppException(
            400,
            "Solo se puede cambiar de plan en suscripciones activas o por vencer",
            code="INVALID_SUBSCRIPTION_STATUS",
        )

    if new_plan_id == current.plan_id:
        raise AppException(400, "El nuevo plan debe ser diferente al plan actual", code="SAME_PLAN")

    new_plan = db.get(Plan, new_plan_id)
    if new_plan is None:
        raise AppException(404, "Nuevo plan no encontrado", code="PLAN_NOT_FOUND")
    if not new_plan.is_active:
        raise AppException(400, "El nuevo plan se encuentra desactivado", code="PLAN_INACTIVE")

    remaining_days = count_service_days(today, current.end_date, current.service_days_snapshot)
    if remaining_days <= 0:
        raise AppException(400, "No quedan días de servicio disponibles para realizar el cambio de plan", code="NO_REMAINING_DAYS")

    client = db.get(Client, current.client_id)
    valid_applied_sum = calculate_valid_applied_sum(db, current.id)

    old_daily_rate = to_decimal(current.agreed_price) / Decimal(current.total_service_days)
    unused_value = (old_daily_rate * Decimal(remaining_days)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    unused_value = min(unused_value, valid_applied_sum)

    new_plan_full_days = plan_total_service_days(new_plan.duration_type, new_plan.service_days)
    new_prorated_cost = (
        (to_decimal(new_plan.price) / Decimal(new_plan_full_days)) * Decimal(remaining_days)
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    difference = (new_prorated_cost - unused_value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    # Cancelar suscripción actual antes de crear la nueva (respeta índice único parcial RF-21)
    current.status = "cancelada"
    current.notes = f"{current.notes} | Cambio de plan a {new_plan.name}".strip(" |")
    current.updated_at = now_utc()
    db.flush()

    new_end_date = calculate_end_date(today, remaining_days, new_plan.service_days)
    new_sub = Subscription(
        client_id=client.id,
        plan_id=new_plan.id,
        plan_name_snapshot=new_plan.name,
        duration_type_snapshot=new_plan.duration_type,
        service_days_snapshot=new_plan.service_days,
        included_meals_snapshot=new_plan.included_meals,
        agreed_price=new_prorated_cost,
        total_service_days=remaining_days,
        start_date=today,
        end_date=new_end_date,
        status="pendiente_pago",
        notes=f"Cambio desde suscripción #{current.id} ({current.plan_name_snapshot})",
        created_by=user.id,
        created_at=now_utc(),
        updated_at=now_utc(),
    )
    db.add(new_sub)
    db.flush()

    credit_used = Decimal("0.00")
    credit_generated = Decimal("0.00")
    amount_to_pay = Decimal("0.00")

    if difference > Decimal("0.00"):
        # Upgrade
        if unused_value > Decimal("0.00"):
            create_internal_payment(
                db=db,
                client=client,
                subscription=new_sub,
                amount=unused_value,
                method="prorrateo_plan",
                payment_date=today,
                notes=f"Crédito prorrateado desde suscripción #{current.id}",
                user=user,
            )
        available_credit = to_decimal(client.credit_balance)
        if available_credit > Decimal("0.00"):
            credit_used = min(available_credit, difference)
            client.credit_balance = to_decimal(available_credit - credit_used)
            client.updated_at = now_utc()
            create_internal_payment(
                db=db,
                client=client,
                subscription=new_sub,
                amount=credit_used,
                method="saldo_a_favor",
                payment_date=today,
                notes="Saldo a favor aplicado a diferencia por cambio de plan",
                user=user,
            )
        amount_to_pay = to_decimal(difference - credit_used)
    elif difference < Decimal("0.00"):
        # Downgrade
        credit_generated = to_decimal(abs(difference))
        client.credit_balance = to_decimal(to_decimal(client.credit_balance) + credit_generated)
        client.updated_at = now_utc()
        if new_prorated_cost > Decimal("0.00"):
            create_internal_payment(
                db=db,
                client=client,
                subscription=new_sub,
                amount=new_prorated_cost,
                method="prorrateo_plan",
                payment_date=today,
                notes=f"Prorrateo desde suscripción #{current.id} (excedente acreditado: S/ {credit_generated:.2f})",
                user=user,
            )
        amount_to_pay = Decimal("0.00")
    else:
        if new_prorated_cost > Decimal("0.00"):
            create_internal_payment(
                db=db,
                client=client,
                subscription=new_sub,
                amount=new_prorated_cost,
                method="prorrateo_plan",
                payment_date=today,
                notes=f"Prorrateo equivalente desde suscripción #{current.id}",
                user=user,
            )
        amount_to_pay = Decimal("0.00")

    sync_single_subscription_status(db, new_sub, today)

    record_audit(
        db=db,
        entity_type="subscription",
        entity_id=new_sub.id,
        action="CHANGE_PLAN",
        user=user,
        details={
            "old_subscription_id": current.id,
            "old_plan": current.plan_name_snapshot,
            "new_plan": new_plan.name,
            "remaining_days": remaining_days,
            "unused_value": str(unused_value),
            "new_prorated_cost": str(new_prorated_cost),
            "difference": str(difference),
            "credit_used": str(credit_used),
            "credit_generated": str(credit_generated),
            "amount_to_pay": str(amount_to_pay),
        },
    )
    db.commit()
    db.refresh(new_sub)

    return {
        "old_subscription_id": current.id,
        "new_subscription": serialize_subscription(db, new_sub, today),
        "remaining_days": remaining_days,
        "unused_value": decimal_to_float(unused_value),
        "new_prorated_cost": decimal_to_float(new_prorated_cost),
        "difference": decimal_to_float(difference),
        "credit_used": decimal_to_float(credit_used),
        "credit_generated": decimal_to_float(credit_generated),
        "amount_to_pay": decimal_to_float(amount_to_pay),
    }


def cancel_subscription(
    db: Session,
    subscription_id: int,
    reason: str,
    user: User,
    reference_date: Optional[date] = None,
) -> dict[str, Any]:
    today = reference_date or today_lima()
    sub = db.get(Subscription, subscription_id)
    if sub is None:
        raise AppException(404, "Suscripción no encontrada", code="SUBSCRIPTION_NOT_FOUND")
    if sub.status == "cancelada":
        raise AppException(400, "La suscripción ya se encuentra cancelada", code="ALREADY_CANCELLED")

    old_status = sub.status
    sub.status = "cancelada"
    sub.notes = f"{sub.notes} | Cancelada: {reason}".strip(" |")
    sub.updated_at = now_utc()

    record_audit(
        db=db,
        entity_type="subscription",
        entity_id=sub.id,
        action="CANCEL",
        user=user,
        details={"previous_status": old_status, "reason": reason},
    )
    db.commit()
    db.refresh(sub)
    return serialize_subscription(db, sub, today)

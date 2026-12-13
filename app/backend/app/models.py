from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('admin','operador')", name="ck_users_role"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(180), nullable=False, unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="operador")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    failed_login_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    locked_until: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)

    sessions: Mapped[list["UserSession"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class UserSession(Base):
    __tablename__ = "user_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    last_activity_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship(back_populates="sessions")


class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class Client(Base):
    __tablename__ = "clients"
    __table_args__ = (
        CheckConstraint("credit_balance >= 0", name="ck_clients_credit_non_negative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    dni: Mapped[str] = mapped_column(String(8), nullable=False, unique=True, index=True)
    phone: Mapped[str] = mapped_column(String(9), nullable=False, unique=True, index=True)
    address: Mapped[str] = mapped_column(String(255), nullable=False)
    reference: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    zone: Mapped[str] = mapped_column(String(80), nullable=False, default="General", index=True)
    route_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    email: Mapped[Optional[str]] = mapped_column(String(180), nullable=True)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    credit_balance: Mapped[Decimal] = mapped_column(Numeric(10, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)

    subscriptions: Mapped[list["Subscription"]] = relationship(back_populates="client")
    payments: Mapped[list["Payment"]] = relationship(back_populates="client")
    deliveries: Mapped[list["Delivery"]] = relationship(back_populates="client")


class Plan(Base):
    __tablename__ = "plans"
    __table_args__ = (
        CheckConstraint("price > 0", name="ck_plans_price_positive"),
        CheckConstraint("duration_type IN ('semanal','quincenal','mensual')", name="ck_plans_duration_type"),
        CheckConstraint("service_days IN ('lunes_a_viernes','lunes_a_sabado')", name="ck_plans_service_days"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2, asdecimal=True), nullable=False)
    duration_type: Mapped[str] = mapped_column(String(20), nullable=False)
    service_days: Mapped[str] = mapped_column(String(25), nullable=False)
    included_meals: Mapped[str] = mapped_column(String(150), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)

    subscriptions: Mapped[list["Subscription"]] = relationship(back_populates="plan")


class Subscription(Base):
    __tablename__ = "subscriptions"
    __table_args__ = (
        CheckConstraint("agreed_price >= 0", name="ck_subscriptions_agreed_price"),
        CheckConstraint("total_service_days > 0", name="ck_subscriptions_total_service_days"),
        CheckConstraint(
            "status IN ('pendiente_pago','activa','por_vencer','vencida','suspendida','cancelada')",
            name="ck_subscriptions_status",
        ),
        Index(
            "uq_client_live_subscription",
            "client_id",
            unique=True,
            sqlite_where=text("status IN ('pendiente_pago','activa','por_vencer','suspendida')"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    client_id: Mapped[int] = mapped_column(Integer, ForeignKey("clients.id"), nullable=False, index=True)
    plan_id: Mapped[int] = mapped_column(Integer, ForeignKey("plans.id"), nullable=False, index=True)
    plan_name_snapshot: Mapped[str] = mapped_column(String(120), nullable=False)
    duration_type_snapshot: Mapped[str] = mapped_column(String(20), nullable=False)
    service_days_snapshot: Mapped[str] = mapped_column(String(25), nullable=False)
    included_meals_snapshot: Mapped[str] = mapped_column(String(150), nullable=False)
    agreed_price: Mapped[Decimal] = mapped_column(Numeric(10, 2, asdecimal=True), nullable=False)
    total_service_days: Mapped[int] = mapped_column(Integer, nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    end_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pendiente_pago", index=True)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_by: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)

    client: Mapped["Client"] = relationship(back_populates="subscriptions")
    plan: Mapped["Plan"] = relationship(back_populates="subscriptions")
    suspensions: Mapped[list["SubscriptionSuspension"]] = relationship(
        back_populates="subscription", order_by="SubscriptionSuspension.start_date"
    )
    payments: Mapped[list["Payment"]] = relationship(back_populates="subscription")


class SubscriptionSuspension(Base):
    __tablename__ = "subscription_suspensions"
    __table_args__ = (
        CheckConstraint("suspended_service_days > 0", name="ck_suspensions_days_positive"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    subscription_id: Mapped[int] = mapped_column(Integer, ForeignKey("subscriptions.id"), nullable=False, index=True)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    reason: Mapped[str] = mapped_column(String(255), nullable=False)
    suspended_service_days: Mapped[int] = mapped_column(Integer, nullable=False)
    previous_end_date: Mapped[date] = mapped_column(Date, nullable=False)
    new_end_date: Mapped[date] = mapped_column(Date, nullable=False)
    created_by: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    subscription: Mapped["Subscription"] = relationship(back_populates="suspensions")


class Payment(Base):
    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_payments_amount_positive"),
        CheckConstraint("applied_amount >= 0", name="ck_payments_applied_non_negative"),
        CheckConstraint("credit_generated >= 0", name="ck_payments_credit_non_negative"),
        CheckConstraint(
            "method IN ('efectivo','yape','plin','transferencia','saldo_a_favor','prorrateo_plan')",
            name="ck_payments_method",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    receipt_number: Mapped[str] = mapped_column(String(30), nullable=False, unique=True, index=True)
    client_id: Mapped[int] = mapped_column(Integer, ForeignKey("clients.id"), nullable=False, index=True)
    subscription_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("subscriptions.id"), nullable=True, index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2, asdecimal=True), nullable=False)
    applied_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2, asdecimal=True), nullable=False)
    credit_generated: Mapped[Decimal] = mapped_column(Numeric(10, 2, asdecimal=True), nullable=False, default=Decimal("0.00"))
    payment_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    method: Mapped[str] = mapped_column(String(25), nullable=False)
    is_internal: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    operation_number: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    voucher_path: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    is_voided: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    void_reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    voided_by: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    voided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    client: Mapped["Client"] = relationship(back_populates="payments")
    subscription: Mapped[Optional["Subscription"]] = relationship(back_populates="payments")
    voided_by_user: Mapped[Optional["User"]] = relationship(foreign_keys=[voided_by])


class DailyMenu(Base):
    __tablename__ = "daily_menus"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    menu_date: Mapped[date] = mapped_column(Date, nullable=False, unique=True, index=True)
    entrada: Mapped[str] = mapped_column(String(200), nullable=False)
    plato_fondo: Mapped[str] = mapped_column(String(200), nullable=False)
    bebida: Mapped[str] = mapped_column(String(150), nullable=False)
    postre: Mapped[str] = mapped_column(String(150), nullable=False)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_by: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)


class Delivery(Base):
    __tablename__ = "deliveries"
    __table_args__ = (
        UniqueConstraint("delivery_date", "client_id", name="uq_delivery_date_client"),
        CheckConstraint(
            "status IN ('pendiente','entregada','no_entregada','reprogramada')",
            name="ck_deliveries_status",
        ),
        CheckConstraint(
            "non_delivery_policy IS NULL OR non_delivery_policy IN ('reponer','descontar')",
            name="ck_deliveries_policy",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    delivery_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    client_id: Mapped[int] = mapped_column(Integer, ForeignKey("clients.id"), nullable=False, index=True)
    subscription_id: Mapped[int] = mapped_column(Integer, ForeignKey("subscriptions.id"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pendiente")
    delivered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    failure_reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    non_delivery_policy: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    policy_applied: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    rescheduled_to_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    zone_snapshot: Mapped[str] = mapped_column(String(80), nullable=False, default="General")
    route_order_snapshot: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    updated_by: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)

    client: Mapped["Client"] = relationship(back_populates="deliveries")
    subscription: Mapped["Subscription"] = relationship()


class BusinessSettings(Base):
    __tablename__ = "business_settings"
    __table_args__ = (
        CheckConstraint("id = 1", name="ck_business_settings_singleton"),
        CheckConstraint(
            "default_non_delivery_policy IN ('reponer','descontar')",
            name="ck_business_settings_policy",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    business_name: Mapped[str] = mapped_column(String(150), nullable=False, default="Mi Pensión de Comidas")
    ruc: Mapped[Optional[str]] = mapped_column(String(11), nullable=True)
    logo_path: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    phone: Mapped[str] = mapped_column(String(20), nullable=False, default="")
    address: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    default_non_delivery_policy: Mapped[str] = mapped_column(String(20), nullable=False, default="reponer")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entity_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    entity_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    user_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    user_email: Mapped[str] = mapped_column(String(180), nullable=False, default="system")
    details_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, index=True)

"""Analytics, Executive Dashboard (KPIs + 6-month charts), and Report Export service (RF-28..RF-30, BR-05)."""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clients.protocols import EventsGateway, TicketsGateway
from app.config import (
    CURRENCY_SYMBOL,
    PAYMENT_METHODS,
    PAYMENT_STATUS_CONFIRMED,
    PAYMENT_STATUS_REFUNDED,
)
from app.models import Payment, Refund
from app.schemas import (
    DashboardChartsResponse,
    DashboardKPIsResponse,
    EventChartPoint,
    MonthlyChartPoint,
    PaymentMethodChartPoint,
    ReportPreviewResponse,
)
from app.security import CurrentUser
from app.services.settings_service import SettingsService
from app.utils.excel_utils import generate_report_excel
from app.utils.pdf_utils import generate_report_pdf
from app.utils.time_utils import (
    ensure_lima,
    format_date_pe,
    format_datetime_pe,
    last_n_months_lima,
    now_lima,
    to_decimal,
)

ReportType = Literal["sales", "attendance", "refunds"]


class AnalyticsService:
    """Computes net-revenue KPIs, 6-month series, and filterable reports strictly excluding refunds."""

    def __init__(
        self,
        *,
        tickets_client: TicketsGateway,
        events_client: EventsGateway,
        settings_service: SettingsService,
        upload_dir: Path,
    ) -> None:
        self.tickets_client = tickets_client
        self.events_client = events_client
        self.settings_service = settings_service
        self.upload_dir = upload_dir

    def get_dashboard_kpis(self, db: Session, current_user: CurrentUser) -> DashboardKPIsResponse:
        organizer_scope = current_user.id if current_user.role == "organizador" else None
        payments = self._load_scoped_payments(db, organizer_scope)

        now = now_lima()
        current_ym = now.strftime("%Y-%m")

        net_revenue_total = Decimal("0.00")
        net_revenue_month = Decimal("0.00")
        tickets_sold = 0
        confirmed_count = 0
        refunds_total = Decimal("0.00")
        refunds_count = 0

        for payment in payments:
            amount_dec = to_decimal(payment.amount)
            if payment.status == PAYMENT_STATUS_CONFIRMED:
                net_revenue_total += amount_dec
                tickets_sold += int(payment.quantity)
                confirmed_count += 1
                if ensure_lima(payment.paid_at).strftime("%Y-%m") == current_ym:
                    net_revenue_month += amount_dec
            elif payment.status == PAYMENT_STATUS_REFUNDED:
                refunds_total += amount_dec
                refunds_count += 1

        events_summary = self.events_client.get_summary(organizer_id=organizer_scope)
        active_events = int(
            events_summary.get("active_events_count", events_summary.get("active_events", 0)) or 0
        )
        avg_occupancy = _extract_occupancy_pct(events_summary)

        return DashboardKPIsResponse(
            currency=CURRENCY_SYMBOL,
            timezone="America/Lima",
            net_revenue_total=float(to_decimal(net_revenue_total)),
            net_revenue_month=float(to_decimal(net_revenue_month)),
            tickets_sold=tickets_sold,
            confirmed_payments_count=confirmed_count,
            refunds_total_amount=float(to_decimal(refunds_total)),
            refunds_count=refunds_count,
            active_events_count=active_events,
            average_occupancy_pct=round(avg_occupancy, 2),
        )

    def get_dashboard_charts(self, db: Session, current_user: CurrentUser) -> DashboardChartsResponse:
        organizer_scope = current_user.id if current_user.role == "organizador" else None
        confirmed_payments = [
            p
            for p in self._load_scoped_payments(db, organizer_scope)
            if p.status == PAYMENT_STATUS_CONFIRMED
        ]

        # 1. Exact 6 chronological months (America/Lima), strictly excluding refunded payments
        months = last_n_months_lima(6)
        monthly_buckets: dict[str, dict[str, Any]] = {
            ym: {"year_month": ym, "month_label": label, "net_revenue": Decimal("0.00"), "tickets_sold": 0}
            for ym, label in months
        }

        event_buckets: dict[int, dict[str, Any]] = {}
        method_buckets: dict[str, dict[str, Any]] = {
            method: {
                "payment_method": method,
                "net_revenue": Decimal("0.00"),
                "tickets_sold": 0,
                "payments_count": 0,
            }
            for method in PAYMENT_METHODS
        }

        for payment in confirmed_payments:
            amount_dec = to_decimal(payment.amount)
            qty = int(payment.quantity)
            ym = ensure_lima(payment.paid_at).strftime("%Y-%m")

            if ym in monthly_buckets:
                monthly_buckets[ym]["net_revenue"] += amount_dec
                monthly_buckets[ym]["tickets_sold"] += qty

            if payment.event_id not in event_buckets:
                event_buckets[payment.event_id] = {
                    "event_id": payment.event_id,
                    "event_title": payment.event_title,
                    "net_revenue": Decimal("0.00"),
                    "tickets_sold": 0,
                    "payments_count": 0,
                }
            event_buckets[payment.event_id]["net_revenue"] += amount_dec
            event_buckets[payment.event_id]["tickets_sold"] += qty
            event_buckets[payment.event_id]["payments_count"] += 1

            method_key = payment.payment_method
            if method_key not in method_buckets:
                method_buckets[method_key] = {
                    "payment_method": method_key,
                    "net_revenue": Decimal("0.00"),
                    "tickets_sold": 0,
                    "payments_count": 0,
                }
            method_buckets[method_key]["net_revenue"] += amount_dec
            method_buckets[method_key]["tickets_sold"] += qty
            method_buckets[method_key]["payments_count"] += 1

        monthly_series = [
            MonthlyChartPoint(
                year_month=monthly_buckets[ym]["year_month"],
                month_label=monthly_buckets[ym]["month_label"],
                net_revenue=float(to_decimal(monthly_buckets[ym]["net_revenue"])),
                tickets_sold=monthly_buckets[ym]["tickets_sold"],
            )
            for ym, _label in months
        ]

        by_event = sorted(
            (
                EventChartPoint(
                    event_id=entry["event_id"],
                    event_title=entry["event_title"],
                    net_revenue=float(to_decimal(entry["net_revenue"])),
                    tickets_sold=entry["tickets_sold"],
                    payments_count=entry["payments_count"],
                )
                for entry in event_buckets.values()
            ),
            key=lambda item: (-item.net_revenue, item.event_id),
        )

        by_method = [
            PaymentMethodChartPoint(
                payment_method=entry["payment_method"],
                net_revenue=float(to_decimal(entry["net_revenue"])),
                tickets_sold=entry["tickets_sold"],
                payments_count=entry["payments_count"],
            )
            for entry in method_buckets.values()
        ]

        return DashboardChartsResponse(
            currency=CURRENCY_SYMBOL,
            timezone="America/Lima",
            monthly_last_6_months=monthly_series,
            by_event=by_event,
            by_payment_method=by_method,
        )

    def build_report(
        self,
        db: Session,
        current_user: CurrentUser,
        *,
        report_type: ReportType = "sales",
        event_id: Optional[int] = None,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        payment_method: Optional[str] = None,
    ) -> ReportPreviewResponse:
        organizer_scope = current_user.id if current_user.role == "organizador" else None
        generated_at = format_datetime_pe(now_lima())
        filters = {
            "report_type": report_type,
            "event_id": event_id,
            "date_from": date_from.isoformat() if date_from else None,
            "date_to": date_to.isoformat() if date_to else None,
            "payment_method": payment_method,
        }

        if report_type == "refunds":
            summary, rows = self._build_refunds_report(
                db,
                organizer_scope=organizer_scope,
                event_id=event_id,
                date_from=date_from,
                date_to=date_to,
                payment_method=payment_method,
            )
        elif report_type == "attendance":
            summary, rows = self._build_attendance_report(
                organizer_scope=organizer_scope,
                event_id=event_id,
                date_from=date_from,
                date_to=date_to,
            )
        else:
            summary, rows = self._build_sales_report(
                db,
                organizer_scope=organizer_scope,
                event_id=event_id,
                date_from=date_from,
                date_to=date_to,
                payment_method=payment_method,
            )

        return ReportPreviewResponse(
            report_type=report_type,
            currency=CURRENCY_SYMBOL,
            timezone="America/Lima",
            generated_at=generated_at,
            filters=filters,
            summary=summary,
            rows=rows,
        )

    def export_report_excel(
        self,
        db: Session,
        current_user: CurrentUser,
        *,
        report_type: ReportType = "sales",
        event_id: Optional[int] = None,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        payment_method: Optional[str] = None,
    ) -> bytes:
        report = self.build_report(
            db,
            current_user,
            report_type=report_type,
            event_id=event_id,
            date_from=date_from,
            date_to=date_to,
            payment_method=payment_method,
        )
        platform_settings = self.settings_service.get_or_create_settings(db)
        return generate_report_excel(
            report_type=report.report_type,
            generated_at=report.generated_at,
            summary=report.summary,
            rows=report.rows,
            platform_settings=platform_settings,
        )

    def export_report_pdf(
        self,
        db: Session,
        current_user: CurrentUser,
        *,
        report_type: ReportType = "sales",
        event_id: Optional[int] = None,
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        payment_method: Optional[str] = None,
    ) -> bytes:
        report = self.build_report(
            db,
            current_user,
            report_type=report_type,
            event_id=event_id,
            date_from=date_from,
            date_to=date_to,
            payment_method=payment_method,
        )
        platform_settings = self.settings_service.get_or_create_settings(db)
        logo_path = self.settings_service.get_logo_path(platform_settings)
        return generate_report_pdf(
            report_type=report.report_type,
            generated_at=report.generated_at,
            summary=report.summary,
            rows=report.rows,
            platform_settings=platform_settings,
            logo_path=logo_path,
        )

    def _load_scoped_payments(self, db: Session, organizer_scope: Optional[int]) -> list[Payment]:
        stmt = select(Payment)
        if organizer_scope is not None:
            stmt = stmt.where(Payment.organizer_id == organizer_scope)
        stmt = stmt.order_by(Payment.paid_at.desc(), Payment.id.desc())
        return list(db.scalars(stmt).all())

    def _build_sales_report(
        self,
        db: Session,
        *,
        organizer_scope: Optional[int],
        event_id: Optional[int],
        date_from: Optional[date],
        date_to: Optional[date],
        payment_method: Optional[str],
    ) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        stmt = select(Payment).where(Payment.status == PAYMENT_STATUS_CONFIRMED)
        if organizer_scope is not None:
            stmt = stmt.where(Payment.organizer_id == organizer_scope)
        if event_id is not None:
            stmt = stmt.where(Payment.event_id == event_id)
        if payment_method:
            stmt = stmt.where(Payment.payment_method == payment_method)
        stmt = stmt.order_by(Payment.paid_at.desc(), Payment.id.desc())

        payments = list(db.scalars(stmt).all())
        rows: list[dict[str, Any]] = []
        net_total = Decimal("0.00")
        discount_total = Decimal("0.00")
        tickets_sold = 0

        for payment in payments:
            paid_local = ensure_lima(payment.paid_at)
            if not _date_matches(paid_local.date(), date_from, date_to):
                continue
            amount_dec = to_decimal(payment.amount)
            discount_dec = to_decimal(payment.discount_amount)
            net_total += amount_dec
            discount_total += discount_dec
            tickets_sold += int(payment.quantity)
            rows.append(
                {
                    "payment_id": payment.id,
                    "receipt_number": payment.receipt_number,
                    "order_code": payment.order_code,
                    "paid_date": format_date_pe(paid_local),
                    "paid_at": format_datetime_pe(paid_local),
                    "event_id": payment.event_id,
                    "event_title": payment.event_title,
                    "zone_name": payment.zone_name,
                    "buyer_name": payment.buyer_name,
                    "buyer_email": payment.buyer_email,
                    "quantity": int(payment.quantity),
                    "subtotal_amount": float(to_decimal(payment.subtotal_amount)),
                    "coupon_code": payment.coupon_code,
                    "discount_amount": float(discount_dec),
                    "amount": float(amount_dec),
                    "payment_method": payment.payment_method,
                    "operation_number": payment.operation_number,
                    "status": payment.status,
                }
            )

        summary = {
            "total_records": len(rows),
            "tickets_sold": tickets_sold,
            "total_discount": float(to_decimal(discount_total)),
            "net_revenue_total": float(to_decimal(net_total)),
            "currency": CURRENCY_SYMBOL,
        }
        return summary, rows

    def _build_refunds_report(
        self,
        db: Session,
        *,
        organizer_scope: Optional[int],
        event_id: Optional[int],
        date_from: Optional[date],
        date_to: Optional[date],
        payment_method: Optional[str],
    ) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        stmt = (
            select(Refund, Payment)
            .join(Payment, Refund.payment_id == Payment.id)
            .order_by(Refund.refunded_at.desc(), Refund.id.desc())
        )
        if organizer_scope is not None:
            stmt = stmt.where(Payment.organizer_id == organizer_scope)
        if event_id is not None:
            stmt = stmt.where(Payment.event_id == event_id)
        if payment_method:
            stmt = stmt.where(Payment.payment_method == payment_method)

        rows: list[dict[str, Any]] = []
        total_refunded = Decimal("0.00")
        tickets_refunded = 0

        for refund, payment in db.execute(stmt).all():
            ref_local = ensure_lima(refund.refunded_at)
            if not _date_matches(ref_local.date(), date_from, date_to):
                continue
            amount_dec = to_decimal(refund.amount)
            total_refunded += amount_dec
            tickets_refunded += int(payment.quantity)
            rows.append(
                {
                    "refund_id": refund.id,
                    "payment_id": payment.id,
                    "receipt_number": payment.receipt_number,
                    "order_code": payment.order_code,
                    "refunded_date": format_date_pe(ref_local),
                    "refunded_at": format_datetime_pe(ref_local),
                    "event_id": payment.event_id,
                    "event_title": payment.event_title,
                    "zone_name": payment.zone_name,
                    "buyer_name": payment.buyer_name,
                    "quantity": int(payment.quantity),
                    "amount": float(amount_dec),
                    "payment_method": payment.payment_method,
                    "reason": refund.reason,
                    "refunded_by_name": refund.refunded_by_name,
                    "capacity_released": bool(refund.capacity_released),
                }
            )

        summary = {
            "total_records": len(rows),
            "tickets_refunded": tickets_refunded,
            "refunds_total_amount": float(to_decimal(total_refunded)),
            "currency": CURRENCY_SYMBOL,
        }
        return summary, rows

    def _build_attendance_report(
        self,
        *,
        organizer_scope: Optional[int],
        event_id: Optional[int],
        date_from: Optional[date],
        date_to: Optional[date],
    ) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        raw_rows = self.tickets_client.get_attendance_report(
            event_id=event_id,
            date_from=date_from,
            date_to=date_to,
            organizer_id=organizer_scope,
        )
        rows: list[dict[str, Any]] = []
        checked_in_count = 0
        for row in raw_rows:
            if organizer_scope is not None and row.get("organizer_id") not in (None, organizer_scope):
                continue
            status = str(row.get("status", "emitido"))
            if status == "usado":
                checked_in_count += 1
            rows.append(
                {
                    "ticket_code": row.get("ticket_code", "-"),
                    "event_id": row.get("event_id"),
                    "event_title": row.get("event_title", "-"),
                    "zone_name": row.get("zone_name", "-"),
                    "attendee_name": row.get("attendee_name", "-"),
                    "attendee_dni": row.get("attendee_dni"),
                    "status": status,
                    "checked_in_at": row.get("checked_in_at"),
                    "checked_in_by_name": row.get("checked_in_by_name"),
                }
            )

        summary = {
            "total_records": len(rows),
            "checked_in_count": checked_in_count,
            "pending_count": max(0, len(rows) - checked_in_count),
        }
        return summary, rows


def _extract_occupancy_pct(events_summary: dict[str, Any]) -> float:
    if "average_occupancy_pct" in events_summary and events_summary["average_occupancy_pct"] is not None:
        return float(events_summary["average_occupancy_pct"])
    total_cap = float(events_summary.get("total_capacity", 0) or 0)
    sold_cap = float(events_summary.get("sold_capacity", 0) or 0)
    if total_cap > 0:
        return (sold_cap / total_cap) * 100.0
    return 0.0


def _date_matches(target: date, date_from: Optional[date], date_to: Optional[date]) -> bool:
    if date_from is not None and target < date_from:
        return False
    if date_to is not None and target > date_to:
        return False
    return True

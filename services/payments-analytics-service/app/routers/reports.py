"""Filterable reports preview, Excel (.xlsx), and PDF export router (RF-30)."""
from __future__ import annotations

from datetime import date
from typing import Literal, Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_analytics_service
from app.schemas import ReportPreviewResponse
from app.security import CurrentUser, require_roles
from app.services.analytics_service import AnalyticsService

router = APIRouter(prefix="/api/payments/reports", tags=["Reportes"])

ReportTypeParam = Literal["sales", "attendance", "refunds"]
PaymentMethodParam = Literal["yape", "plin", "tarjeta", "transferencia"]


@router.get(
    "/sales",
    response_model=ReportPreviewResponse,
    summary="Vista previa de reportes filtrables de ventas, asistentes o reembolsos (RF-30)",
)
def report_preview(
    report_type: ReportTypeParam = Query(default="sales"),
    event_id: Optional[int] = Query(default=None, ge=1),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    payment_method: Optional[PaymentMethodParam] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles("admin", "organizador")),
    service: AnalyticsService = Depends(get_analytics_service),
) -> ReportPreviewResponse:
    return service.build_report(
        db,
        current_user,
        report_type=report_type,
        event_id=event_id,
        date_from=date_from,
        date_to=date_to,
        payment_method=payment_method,
    )


@router.get(
    "/export/excel",
    summary="Exportar reporte filtrado en Excel (.xlsx) (RF-30)",
)
def export_excel(
    report_type: ReportTypeParam = Query(default="sales"),
    event_id: Optional[int] = Query(default=None, ge=1),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    payment_method: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles("admin", "organizador")),
    service: AnalyticsService = Depends(get_analytics_service),
) -> Response:
    xlsx_bytes = service.export_report_excel(
        db,
        current_user,
        report_type=report_type,
        event_id=event_id,
        date_from=date_from,
        date_to=date_to,
        payment_method=payment_method,
    )
    filename = f"ticketwave-reporte-{report_type}.xlsx"
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get(
    "/export/pdf",
    summary="Exportar reporte filtrado en PDF (RF-30)",
)
def export_pdf(
    report_type: ReportTypeParam = Query(default="sales"),
    event_id: Optional[int] = Query(default=None, ge=1),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    payment_method: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles("admin", "organizador")),
    service: AnalyticsService = Depends(get_analytics_service),
) -> Response:
    pdf_bytes = service.export_report_pdf(
        db,
        current_user,
        report_type=report_type,
        event_id=event_id,
        date_from=date_from,
        date_to=date_to,
        payment_method=payment_method,
    )
    filename = f"ticketwave-reporte-{report_type}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )

"""Executive dashboard KPIs and 6-month chart router (RF-28, RF-29)."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_analytics_service
from app.schemas import DashboardChartsResponse, DashboardKPIsResponse
from app.security import CurrentUser, require_roles
from app.services.analytics_service import AnalyticsService

router = APIRouter(prefix="/api/payments/dashboard", tags=["Dashboard"])


@router.get(
    "/kpis",
    response_model=DashboardKPIsResponse,
    summary="KPIs ejecutivos excluyendo reembolsos de ingresos netos (RF-28)",
)
def dashboard_kpis(
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles("admin", "organizador")),
    service: AnalyticsService = Depends(get_analytics_service),
) -> DashboardKPIsResponse:
    return service.get_dashboard_kpis(db, current_user)


@router.get(
    "/charts",
    response_model=DashboardChartsResponse,
    summary="Gráficos de los últimos 6 meses y comparativas por evento y método (RF-29)",
)
def dashboard_charts(
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_roles("admin", "organizador")),
    service: AnalyticsService = Depends(get_analytics_service),
) -> DashboardChartsResponse:
    return service.get_dashboard_charts(db, current_user)

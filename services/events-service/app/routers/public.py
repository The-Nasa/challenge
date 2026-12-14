"""Public catalog and cover image media endpoints (no authentication required — RF-14)."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_db
from app.schemas import EventCategory, EventOut
from app.services import event_service

router = APIRouter(prefix="/api/events", tags=["Catálogo Público"])


@router.get(
    "/public",
    response_model=list[EventOut],
    summary="Catálogo público de eventos sin login (RF-14)",
)
def get_public_events(
    search: str | None = Query(default=None),
    city: str | None = Query(default=None),
    category: EventCategory | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[EventOut]:
    events = event_service.list_public_events(
        db,
        search=search,
        city=city,
        category=category,
        date_from=date_from,
        date_to=date_to,
    )
    return [EventOut.model_validate(ev) for ev in events]


@router.get(
    "/public/{event_id}",
    response_model=EventOut,
    summary="Detalle público de evento y enlace compartible (RF-14)",
)
def get_public_event_detail(
    event_id: int,
    db: Session = Depends(get_db),
) -> EventOut:
    event = event_service.get_public_event(db, event_id)
    return EventOut.model_validate(event)


@router.get(
    "/media/{filename}",
    summary="Obtener imagen de portada de evento",
)
def get_cover_media(
    filename: str,
    settings: Settings = Depends(get_settings),
) -> FileResponse:
    file_path, media_type = event_service.get_media_path(filename, settings)
    return FileResponse(path=file_path, media_type=media_type)

"""QR PNG image and ReportLab PDF ticket generators (RF-19, RF-20)."""
from __future__ import annotations

import io
from dataclasses import dataclass
from decimal import Decimal
from datetime import datetime

import qrcode
from qrcode.constants import ERROR_CORRECT_M
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from app.utils.time_utils import format_ddmmyyyy_hm, format_soles, now_lima


@dataclass(frozen=True)
class ProducerBranding:
    """Branding metadata fetched from payments-analytics-service (with safe fallback)."""

    business_name: str = "TicketWave Perú"
    ruc: str | None = "20601234567"
    logo_url: str | None = None
    phone: str | None = "999888777"
    address: str | None = "Av. Javier Prado Este 1234, Lima"
    support_email: str | None = "soporte@ticketwave.pe"


@dataclass(frozen=True)
class TicketPdfData:
    """Immutable ticket view model rendered into the downloadable PDF."""

    ticket_code: str
    qr_payload: str
    status: str
    event_title: str
    event_start_at: datetime
    venue: str
    zone_name: str
    unit_price: Decimal
    attendee_name: str
    attendee_dni: str | None
    created_at: datetime


def generate_qr_png(payload: str, box_size: int = 10, border: int = 4) -> bytes:
    """Render a scannable PNG QR code image for the given ticket payload."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=ERROR_CORRECT_M,
        box_size=box_size,
        border=border,
    )
    qr.add_data(payload)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0F172A", back_color="white")
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return buffer.getvalue()


def _status_badge_color(status: str) -> colors.Color:
    palette = {
        "emitido": colors.HexColor("#0F766E"),
        "usado": colors.HexColor("#1D4ED8"),
        "reembolsado": colors.HexColor("#B91C1C"),
        "cancelado": colors.HexColor("#64748B"),
    }
    return palette.get(status.lower(), colors.HexColor("#334155"))


def generate_ticket_pdf(ticket: TicketPdfData, branding: ProducerBranding) -> bytes:
    """Generate a clean, scannable A4 PDF ticket embedding the QR PNG image."""
    qr_png = generate_qr_png(ticket.qr_payload, box_size=10, border=3)
    qr_reader = ImageReader(io.BytesIO(qr_png))

    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    pdf.setTitle(f"Entrada {ticket.ticket_code} - {ticket.event_title}")
    pdf.setAuthor(branding.business_name)

    margin = 18 * mm
    card_top = height - 22 * mm
    card_width = width - (2 * margin)
    card_height = 175 * mm
    card_bottom = card_top - card_height

    # Outer card border
    pdf.setStrokeColor(colors.HexColor("#CBD5E1"))
    pdf.setFillColor(colors.white)
    pdf.setLineWidth(1.2)
    pdf.roundRect(margin, card_bottom, card_width, card_height, 8, stroke=1, fill=1)

    # Top brand header banner
    banner_height = 30 * mm
    banner_bottom = card_top - banner_height
    pdf.setFillColor(colors.HexColor("#0F172A"))
    pdf.roundRect(margin, banner_bottom, card_width, banner_height, 8, stroke=0, fill=1)
    # Square off bottom corners of banner
    pdf.rect(margin, banner_bottom, card_width, 6, stroke=0, fill=1)

    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica-Bold", 17)
    pdf.drawString(margin + 10 * mm, card_top - 13 * mm, branding.business_name)

    sub_parts: list[str] = []
    if branding.ruc:
        sub_parts.append(f"RUC: {branding.ruc}")
    if branding.phone:
        sub_parts.append(f"Tel: {branding.phone}")
    if branding.support_email:
        sub_parts.append(branding.support_email)
    pdf.setFont("Helvetica", 9)
    pdf.setFillColor(colors.HexColor("#CBD5E1"))
    pdf.drawString(margin + 10 * mm, card_top - 20 * mm, "  |  ".join(sub_parts))

    if branding.address:
        pdf.drawString(margin + 10 * mm, card_top - 25.5 * mm, branding.address[:90])

    # Status pill in header
    pill_w = 34 * mm
    pill_h = 8 * mm
    pill_x = margin + card_width - pill_w - 8 * mm
    pill_y = card_top - 17 * mm
    pdf.setFillColor(_status_badge_color(ticket.status))
    pdf.roundRect(pill_x, pill_y, pill_w, pill_h, 4, stroke=0, fill=1)
    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica-Bold", 9)
    pdf.drawCentredString(pill_x + pill_w / 2, pill_y + 2.5 * mm, ticket.status.upper())

    # Left column: Event & Attendee details
    left_x = margin + 10 * mm
    cursor_y = banner_bottom - 12 * mm

    pdf.setFillColor(colors.HexColor("#64748B"))
    pdf.setFont("Helvetica-Bold", 8.5)
    pdf.drawString(left_x, cursor_y, "EVENTO")
    cursor_y -= 7 * mm

    pdf.setFillColor(colors.HexColor("#0F172A"))
    pdf.setFont("Helvetica-Bold", 15)
    pdf.drawString(left_x, cursor_y, ticket.event_title[:48])
    cursor_y -= 10 * mm

    details = [
        ("FECHA Y HORA (LIMA)", format_ddmmyyyy_hm(ticket.event_start_at)),
        ("RECINTO", ticket.venue[:52]),
        ("ZONA / LOCALIDAD", ticket.zone_name),
        ("PRECIO", format_soles(ticket.unit_price)),
        ("ASISTENTE", ticket.attendee_name[:52]),
        ("DNI", ticket.attendee_dni or "No registrado"),
        ("EMITIDO EL", format_ddmmyyyy_hm(ticket.created_at)),
    ]

    for label, value in details:
        pdf.setFillColor(colors.HexColor("#64748B"))
        pdf.setFont("Helvetica-Bold", 8)
        pdf.drawString(left_x, cursor_y, label)
        cursor_y -= 5 * mm
        pdf.setFillColor(colors.HexColor("#0F172A"))
        pdf.setFont("Helvetica", 11)
        pdf.drawString(left_x, cursor_y, value)
        cursor_y -= 9.5 * mm

    # Dashed vertical divider separating QR stub
    divider_x = margin + card_width - 66 * mm
    pdf.setStrokeColor(colors.HexColor("#CBD5E1"))
    pdf.setDash(4, 3)
    pdf.line(divider_x, card_bottom + 14 * mm, divider_x, banner_bottom - 6 * mm)
    pdf.setDash()

    # Right column: Scannable QR Code + Alphanumeric ticket code
    qr_size = 50 * mm
    qr_x = divider_x + 8 * mm
    qr_y = banner_bottom - 16 * mm - qr_size
    pdf.drawImage(qr_reader, qr_x, qr_y, width=qr_size, height=qr_size, preserveAspectRatio=True)

    pdf.setFillColor(colors.HexColor("#64748B"))
    pdf.setFont("Helvetica-Bold", 8)
    pdf.drawCentredString(qr_x + qr_size / 2, qr_y - 7 * mm, "CÓDIGO DE ENTRADA")

    pdf.setFillColor(colors.HexColor("#0F172A"))
    pdf.setFont("Courier-Bold", 11)
    pdf.drawCentredString(qr_x + qr_size / 2, qr_y - 13 * mm, ticket.ticket_code)

    pdf.setFillColor(colors.HexColor("#475569"))
    pdf.setFont("Helvetica", 8)
    pdf.drawCentredString(qr_x + qr_size / 2, qr_y - 21 * mm, "Presente este QR en puerta")
    pdf.drawCentredString(qr_x + qr_size / 2, qr_y - 25.5 * mm, "Válido para un único ingreso")

    # Footer bar inside card
    footer_y = card_bottom + 5 * mm
    pdf.setFillColor(colors.HexColor("#64748B"))
    pdf.setFont("Helvetica", 8)
    pdf.drawString(
        left_x,
        footer_y,
        f"Documento generado el {format_ddmmyyyy_hm(now_lima())} (America/Lima). Ticket personal e intransferible.",
    )

    pdf.showPage()
    pdf.save()
    return buffer.getvalue()

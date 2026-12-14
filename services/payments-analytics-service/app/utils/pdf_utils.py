"""Pure ReportLab PDF generators for payment receipts (RF-25) and reports (RF-30)."""
from __future__ import annotations

import io
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image as RLImage
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.models import Payment, PlatformSettings
from app.utils.time_utils import format_datetime_pe, format_soles

PRIMARY_NAVY = colors.HexColor("#0F172A")
ACCENT_INDIGO = colors.HexColor("#4F46E5")
LIGHT_BG = colors.HexColor("#F8FAFC")
BORDER_GRAY = colors.HexColor("#CBD5E1")
MUTED_TEXT = colors.HexColor("#475569")

REPORT_TITLES: dict[str, str] = {
    "sales": "Reporte de Ventas Netas",
    "attendance": "Reporte de Asistentes y Check-In",
    "refunds": "Reporte de Reembolsos",
}


def _safe_text(value: Any) -> str:
    """Escape XML entities and ensure text is safe for ReportLab built-in fonts."""
    if value is None:
        return "-"
    text = str(value)
    text = (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("\u2014", "-")
        .replace("\u2013", "-")
    )
    return text


def _build_logo_flowable(logo_path: Path | None, max_width_mm: float = 32, max_height_mm: float = 16) -> Any:
    """Safely convert a PNG/JPEG/WEBP logo into a ReportLab Image flowable."""
    if not logo_path or not logo_path.is_file():
        return None
    try:
        from PIL import Image as PILImage

        with PILImage.open(logo_path) as img:
            rgb = img.convert("RGBA")
            buf = io.BytesIO()
            rgb.save(buf, format="PNG")
            buf.seek(0)
            width_px, height_px = rgb.size
            if width_px <= 0 or height_px <= 0:
                return None
            ratio = min((max_width_mm * mm) / width_px, (max_height_mm * mm) / height_px)
            return RLImage(buf, width=width_px * ratio, height=height_px * ratio)
    except Exception:
        return None


def _build_branding_header(
    platform_settings: PlatformSettings,
    title_right: str,
    subtitle_right: str,
    logo_path: Path | None,
    styles: Any,
    usable_width: float,
) -> Table:
    """Build reusable producer branding header block for receipts and reports."""
    title_style = ParagraphStyle(
        "BrandTitle",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=13,
        textColor=PRIMARY_NAVY,
        spaceAfter=2,
    )
    meta_style = ParagraphStyle(
        "BrandMeta",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        textColor=MUTED_TEXT,
        leading=11,
    )
    right_title_style = ParagraphStyle(
        "RightTitle",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11.5,
        textColor=ACCENT_INDIGO,
        alignment=2,
        spaceAfter=2,
    )
    right_sub_style = ParagraphStyle(
        "RightSub",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        textColor=PRIMARY_NAVY,
        alignment=2,
        leading=11,
    )

    left_lines = [Paragraph(_safe_text(platform_settings.business_name), title_style)]
    details = []
    if platform_settings.ruc:
        details.append(f"RUC: {_safe_text(platform_settings.ruc)}")
    if platform_settings.address:
        details.append(_safe_text(platform_settings.address))
    contact = []
    if platform_settings.phone:
        contact.append(f"Tel: {_safe_text(platform_settings.phone)}")
    if platform_settings.support_email:
        contact.append(_safe_text(platform_settings.support_email))
    if contact:
        details.append(" | ".join(contact))
    if details:
        left_lines.append(Paragraph("<br/>".join(details), meta_style))

    logo_img = _build_logo_flowable(logo_path)
    right_cell = [
        Paragraph(_safe_text(title_right), right_title_style),
        Paragraph(_safe_text(subtitle_right), right_sub_style),
    ]

    if logo_img is not None:
        header_table = Table(
            [[logo_img, left_lines, right_cell]],
            colWidths=[36 * mm, usable_width - 96 * mm, 60 * mm],
        )
    else:
        header_table = Table(
            [[left_lines, right_cell]],
            colWidths=[usable_width - 62 * mm, 62 * mm],
        )

    header_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
                ("BOX", (0, 0), (-1, -1), 0.75, BORDER_GRAY),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    return header_table


def generate_receipt_pdf(
    payment: Payment,
    platform_settings: PlatformSettings,
    logo_path: Path | None = None,
) -> bytes:
    """Generate a formatted Peruvian purchase receipt PDF for a payment (RF-25)."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"Boleta {payment.receipt_number}",
    )
    styles = getSampleStyleSheet()
    usable_width = A4[0] - 36 * mm
    elements: list[Any] = []

    elements.append(
        _build_branding_header(
            platform_settings=platform_settings,
            title_right="BOLETA DE COMPRA",
            subtitle_right=f"Nro: {payment.receipt_number}<br/>Fecha: {format_datetime_pe(payment.paid_at)}",
            logo_path=logo_path,
            styles=styles,
            usable_width=usable_width,
        )
    )
    elements.append(Spacer(1, 8 * mm))

    section_style = ParagraphStyle(
        "SectionTitle",
        parent=styles["Heading3"],
        fontName="Helvetica-Bold",
        fontSize=10,
        textColor=PRIMARY_NAVY,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "BodyText",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        textColor=PRIMARY_NAVY,
        leading=13,
    )

    elements.append(Paragraph("Datos del Comprador y Operación", section_style))
    buyer_info = [
        ["Comprador:", _safe_text(payment.buyer_name), "Orden:", _safe_text(payment.order_code)],
        ["Correo:", _safe_text(payment.buyer_email), "Estado:", _safe_text(payment.status.upper())],
        [
            "Método de Pago:",
            _safe_text(payment.payment_method.upper()),
            "Nro. Operación:",
            _safe_text(payment.operation_number),
        ],
    ]
    info_table = Table(
        buyer_info,
        colWidths=[32 * mm, usable_width * 0.42 - 12 * mm, 30 * mm, usable_width * 0.58 - 50 * mm],
    )
    info_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (-1, -1), PRIMARY_NAVY),
                ("GRID", (0, 0), (-1, -1), 0.4, BORDER_GRAY),
                ("BACKGROUND", (0, 0), (0, -1), LIGHT_BG),
                ("BACKGROUND", (2, 0), (2, -1), LIGHT_BG),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(info_table)
    elements.append(Spacer(1, 7 * mm))

    elements.append(Paragraph("Detalle de Entradas", section_style))
    items_data = [
        ["Evento", "Zona", "Cant.", "Subtotal"],
        [
            Paragraph(_safe_text(payment.event_title), body_style),
            _safe_text(payment.zone_name),
            str(payment.quantity),
            format_soles(payment.subtotal_amount),
        ],
    ]
    items_table = Table(
        items_data,
        colWidths=[usable_width - 78 * mm, 32 * mm, 16 * mm, 30 * mm],
    )
    items_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), PRIMARY_NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ALIGN", (2, 0), (3, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_GRAY),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(items_table)
    elements.append(Spacer(1, 6 * mm))

    coupon_label = f"Descuento ({payment.coupon_code})" if payment.coupon_code else "Descuento"
    totals_data = [
        ["Subtotal:", format_soles(payment.subtotal_amount)],
        [coupon_label + ":", f"- {format_soles(payment.discount_amount)}"],
        ["TOTAL PAGADO:", format_soles(payment.amount)],
    ]
    totals_table = Table(
        totals_data,
        colWidths=[48 * mm, 32 * mm],
        hAlign="RIGHT",
    )
    totals_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 1), "Helvetica"),
                ("FONTNAME", (0, 2), (-1, 2), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 1), 9),
                ("FONTSIZE", (0, 2), (-1, 2), 10.5),
                ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
                ("BACKGROUND", (0, 2), (-1, 2), LIGHT_BG),
                ("TEXTCOLOR", (0, 2), (-1, 2), ACCENT_INDIGO),
                ("LINEABOVE", (0, 2), (-1, 2), 1.0, PRIMARY_NAVY),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(totals_table)
    elements.append(Spacer(1, 10 * mm))

    footer_style = ParagraphStyle(
        "FooterNote",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8,
        textColor=MUTED_TEXT,
    )
    elements.append(
        Paragraph(
            "Documento emitido electrónicamente por TicketWave (zona horaria America/Lima, moneda Soles S/). "
            "Conserve esta boleta como constancia de su compra.",
            footer_style,
        )
    )

    doc.build(elements)
    return buffer.getvalue()


def generate_report_pdf(
    report_type: str,
    generated_at: str,
    summary: dict[str, Any],
    rows: list[dict[str, Any]],
    platform_settings: PlatformSettings,
    logo_path: Path | None = None,
) -> bytes:
    """Generate a landscape PDF report for sales, attendance, or refunds (RF-30)."""
    buffer = io.BytesIO()
    page_size = landscape(A4)
    doc = SimpleDocTemplate(
        buffer,
        pagesize=page_size,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title=REPORT_TITLES.get(report_type, "Reporte TicketWave"),
    )
    styles = getSampleStyleSheet()
    usable_width = page_size[0] - 28 * mm
    elements: list[Any] = []

    report_title = REPORT_TITLES.get(report_type, "Reporte TicketWave")
    elements.append(
        _build_branding_header(
            platform_settings=platform_settings,
            title_right=report_title.upper(),
            subtitle_right=f"Generado: {generated_at}<br/>Registros: {summary.get('total_records', len(rows))}",
            logo_path=logo_path,
            styles=styles,
            usable_width=usable_width,
        )
    )
    elements.append(Spacer(1, 6 * mm))

    cell_style = ParagraphStyle(
        "CellText",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7.5,
        leading=9.5,
        textColor=PRIMARY_NAVY,
    )

    headers, table_rows, col_widths = _build_report_table_payload(
        report_type, rows, usable_width, cell_style
    )
    data = [headers] + (table_rows if table_rows else [["Sin registros para los filtros seleccionados"] + [""] * (len(headers) - 1)])

    table = Table(data, colWidths=col_widths, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), PRIMARY_NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
                ("GRID", (0, 0), (-1, -1), 0.35, BORDER_GRAY),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(table)
    elements.append(Spacer(1, 6 * mm))

    summary_lines = _format_summary_lines(report_type, summary)
    summary_style = ParagraphStyle(
        "SummaryLine",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9,
        textColor=PRIMARY_NAVY,
    )
    elements.append(Paragraph(" | ".join(summary_lines), summary_style))

    doc.build(elements)
    return buffer.getvalue()


def _build_report_table_payload(
    report_type: str,
    rows: list[dict[str, Any]],
    usable_width: float,
    cell_style: ParagraphStyle,
) -> tuple[list[str], list[list[Any]], list[float]]:
    if report_type == "refunds":
        headers = ["Boleta", "Fecha", "Evento", "Comprador", "Cant.", "Monto (S/)", "Motivo", "Autorizado por"]
        widths = [24 * mm, 22 * mm, 52 * mm, 38 * mm, 14 * mm, 24 * mm, usable_width - 210 * mm, 36 * mm]
        body = [
            [
                _safe_text(r.get("receipt_number")),
                _safe_text(r.get("refunded_date")),
                Paragraph(_safe_text(r.get("event_title")), cell_style),
                Paragraph(_safe_text(r.get("buyer_name")), cell_style),
                str(r.get("quantity", 0)),
                format_soles(r.get("amount", 0)),
                Paragraph(_safe_text(r.get("reason")), cell_style),
                Paragraph(_safe_text(r.get("refunded_by_name")), cell_style),
            ]
            for r in rows
        ]
        return headers, body, widths

    if report_type == "attendance":
        headers = ["Código Ticket", "Evento", "Zona", "Asistente", "DNI", "Estado", "Fecha Check-In"]
        widths = [36 * mm, 64 * mm, 34 * mm, 48 * mm, 24 * mm, 24 * mm, usable_width - 230 * mm]
        body = [
            [
                _safe_text(r.get("ticket_code")),
                Paragraph(_safe_text(r.get("event_title")), cell_style),
                _safe_text(r.get("zone_name")),
                Paragraph(_safe_text(r.get("attendee_name")), cell_style),
                _safe_text(r.get("attendee_dni") or "-"),
                _safe_text(r.get("status")),
                _safe_text(r.get("checked_in_at") or "Pendiente"),
            ]
            for r in rows
        ]
        return headers, body, widths

    # Default: sales
    headers = ["Boleta", "Fecha", "Evento", "Zona", "Comprador", "Cant.", "Método", "Desc. (S/)", "Neto (S/)"]
    widths = [25 * mm, 22 * mm, 56 * mm, 28 * mm, 44 * mm, 14 * mm, 24 * mm, 24 * mm, usable_width - 237 * mm]
    body = [
        [
            _safe_text(r.get("receipt_number")),
            _safe_text(r.get("paid_date")),
            Paragraph(_safe_text(r.get("event_title")), cell_style),
            _safe_text(r.get("zone_name")),
            Paragraph(_safe_text(r.get("buyer_name")), cell_style),
            str(r.get("quantity", 0)),
            _safe_text(str(r.get("payment_method", "")).upper()),
            format_soles(r.get("discount_amount", 0)),
            format_soles(r.get("amount", 0)),
        ]
        for r in rows
    ]
    return headers, body, widths


def _format_summary_lines(report_type: str, summary: dict[str, Any]) -> list[str]:
    if report_type == "refunds":
        return [
            f"Total reembolsos: {summary.get('total_records', 0)}",
            f"Entradas reembolsadas: {summary.get('tickets_refunded', 0)}",
            f"Monto reembolsado: {format_soles(summary.get('refunds_total_amount', 0))}",
        ]
    if report_type == "attendance":
        return [
            f"Total asistentes: {summary.get('total_records', 0)}",
            f"Ingresados: {summary.get('checked_in_count', 0)}",
            f"Pendientes: {summary.get('pending_count', 0)}",
        ]
    return [
        f"Operaciones confirmadas: {summary.get('total_records', 0)}",
        f"Entradas vendidas: {summary.get('tickets_sold', 0)}",
        f"Descuentos: {format_soles(summary.get('total_discount', 0))}",
        f"Ingresos netos: {format_soles(summary.get('net_revenue_total', 0))}",
    ]

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.utils.time_utils import format_currency_pe, format_date_pe, format_datetime_pe

METHOD_LABELS_ES: dict[str, str] = {
    "efectivo": "Efectivo",
    "yape": "Yape",
    "plin": "Plin",
    "transferencia": "Transferencia",
    "saldo_a_favor": "Saldo a favor",
    "prorrateo_plan": "Prorrateo de plan",
}

DELIVERY_STATUS_ES: dict[str, str] = {
    "pendiente": "Pendiente",
    "entregada": "Entregada",
    "no_entregada": "No entregada",
    "reprogramada": "Reprogramada",
}


def _safe_str(val: Any) -> str:
    return "" if val is None else str(val)


def generate_payment_receipt_pdf(
    business: dict[str, Any],
    payment: dict[str, Any],
    client: dict[str, Any],
    subscription: dict[str, Any] | None,
    pending_balance: Any,
    logo_file_path: Path | None = None,
) -> bytes:
    """Genera recibo de pago simple en PDF (RF-27, RF-49)."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        pageCompression=0,
        title=f"Recibo {payment['receipt_number']}",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "BizTitle",
        parent=styles["Heading1"],
        fontSize=16,
        textColor=colors.HexColor("#1E293B"),
        spaceAfter=2,
    )
    sub_style = ParagraphStyle(
        "BizSub",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#475569"),
        leading=13,
    )
    receipt_badge_style = ParagraphStyle(
        "ReceiptBadge",
        parent=styles["Heading2"],
        fontSize=13,
        alignment=2,
        textColor=colors.HexColor("#0F766E"),
    )
    void_style = ParagraphStyle(
        "VoidBanner",
        parent=styles["Heading1"],
        fontSize=18,
        alignment=1,
        textColor=colors.white,
        backColor=colors.HexColor("#DC2626"),
        borderPadding=6,
    )
    section_style = ParagraphStyle(
        "SectionHdr",
        parent=styles["Heading3"],
        fontSize=11,
        textColor=colors.HexColor("#0F172A"),
        spaceBefore=10,
        spaceAfter=4,
    )

    elements: list[Any] = []

    # Encabezado negocio + logo
    biz_lines = [f"<b>{_safe_str(business.get('business_name') or 'Mi Pensión de Comidas')}</b>"]
    if business.get("ruc"):
        biz_lines.append(f"RUC: {business['ruc']}")
    if business.get("address"):
        biz_lines.append(f"Dirección: {business['address']}")
    if business.get("phone"):
        biz_lines.append(f"Teléfono: {business['phone']}")

    left_content: list[Any] = []
    if logo_file_path and logo_file_path.exists():
        try:
            img = Image(str(logo_file_path), width=26 * mm, height=26 * mm, kind="proportional")
            left_content.append(img)
        except Exception:
            pass

    biz_para = Paragraph("<br/>".join(biz_lines), sub_style)
    receipt_para = Paragraph(
        f"RECIBO DE PAGO<br/><b>{payment['receipt_number']}</b><br/>"
        f"<font size='9' color='#475569'>Fecha: {format_date_pe(payment['payment_date'])}</font>",
        receipt_badge_style,
    )

    if left_content:
        header_table = Table([[left_content[0], biz_para, receipt_para]], colWidths=[30 * mm, 88 * mm, 56 * mm])
    else:
        header_table = Table([[biz_para, receipt_para]], colWidths=[114 * mm, 60 * mm])
    header_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 0), (-1, 0), 1, colors.HexColor("#CBD5E1")),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 10),
            ]
        )
    )
    elements.append(header_table)
    elements.append(Spacer(1, 8))

    if payment.get("is_voided"):
        elements.append(Paragraph("ANULADO", void_style))
        elements.append(Spacer(1, 6))
        void_info = f"<b>Motivo de anulación:</b> {_safe_str(payment.get('void_reason'))}"
        if payment.get("voided_at"):
            void_info += f" | <b>Fecha:</b> {format_datetime_pe(payment['voided_at'])}"
        elements.append(Paragraph(void_info, sub_style))
        elements.append(Spacer(1, 8))

    # Datos del cliente
    elements.append(Paragraph("Datos del Cliente", section_style))
    client_rows = [
        ["Cliente:", _safe_str(client.get("full_name")), "DNI:", _safe_str(client.get("dni"))],
        ["Celular:", _safe_str(client.get("phone")), "Zona:", _safe_str(client.get("zone"))],
        ["Dirección:", _safe_str(client.get("address")), "", ""],
    ]
    client_tbl = Table(client_rows, colWidths=[26 * mm, 76 * mm, 22 * mm, 50 * mm])
    client_tbl.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#1E293B")),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(client_tbl)
    elements.append(Spacer(1, 10))

    # Detalle del pago
    elements.append(Paragraph("Detalle del Pago", section_style))
    plan_desc = (
        f"{subscription['plan_name_snapshot']} ({format_date_pe(subscription['start_date'])} - {format_date_pe(subscription['end_date'])})"
        if subscription
        else "Pago adelantado / Saldo a favor"
    )
    method_label = METHOD_LABELS_ES.get(payment["method"], payment["method"])

    detail_rows = [
        ["Concepto", "Detalle"],
        ["Plan / Suscripción", plan_desc],
        ["Método de pago", method_label],
        ["N° de operación", _safe_str(payment.get("operation_number") or "-")],
        ["Monto recibido", format_currency_pe(payment["amount"])],
        ["Monto aplicado al plan", format_currency_pe(payment["applied_amount"])],
        ["Saldo a favor generado", format_currency_pe(payment["credit_generated"])],
        ["Saldo pendiente actual", format_currency_pe(pending_balance)],
    ]
    if payment.get("notes"):
        detail_rows.append(["Observaciones", _safe_str(payment["notes"])])

    detail_tbl = Table(detail_rows, colWidths=[64 * mm, 110 * mm])
    detail_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F766E")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    elements.append(detail_tbl)
    elements.append(Spacer(1, 14))

    footer_text = (
        f"Emitido por {_safe_str(business.get('business_name') or 'Mi Pensión de Comidas')} · "
        f"Documento de control interno (Moneda: Soles S/)"
    )
    elements.append(Paragraph(footer_text, sub_style))

    doc.build(elements)
    return buffer.getvalue()


def _build_report_pdf(
    title: str,
    subtitle: str,
    business_name: str,
    headers: list[str],
    rows: list[list[str]],
    col_widths: list[float] | None = None,
    summary_lines: list[str] | None = None,
    is_landscape: bool = True,
) -> bytes:
    buffer = BytesIO()
    pagesize = landscape(A4) if is_landscape else A4
    doc = SimpleDocTemplate(
        buffer,
        pagesize=pagesize,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        pageCompression=0,
        title=title,
    )
    styles = getSampleStyleSheet()
    hdr_style = ParagraphStyle("RptHdr", parent=styles["Heading1"], fontSize=14, textColor=colors.HexColor("#0F172A"), spaceAfter=2)
    sub_style = ParagraphStyle("RptSub", parent=styles["Normal"], fontSize=9, textColor=colors.HexColor("#475569"), spaceAfter=8)
    cell_style = ParagraphStyle("Cell", parent=styles["Normal"], fontSize=8, leading=10)
    cell_hdr_style = ParagraphStyle("CellHdr", parent=styles["Normal"], fontSize=8.5, textColor=colors.white, leading=10)

    elements: list[Any] = [
        Paragraph(f"{business_name} — {title}", hdr_style),
        Paragraph(subtitle, sub_style),
    ]

    if summary_lines:
        for line in summary_lines:
            elements.append(Paragraph(line, sub_style))
        elements.append(Spacer(1, 4))

    table_data: list[list[Any]] = [[Paragraph(f"<b>{h}</b>", cell_hdr_style) for h in headers]]
    if rows:
        for row in rows:
            table_data.append([Paragraph(_safe_str(c), cell_style) for c in row])
    else:
        table_data.append([Paragraph("Sin registros para los filtros seleccionados", cell_style)] + [""] * (len(headers) - 1))

    tbl = Table(table_data, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F766E")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(tbl)
    doc.build(elements)
    return buffer.getvalue()


def generate_payments_report_pdf(business_name: str, report_data: dict[str, Any], period_label: str) -> bytes:
    headers = ["Recibo", "Fecha", "Cliente", "DNI", "Plan", "Método", "N° Op.", "Monto", "Estado"]
    rows: list[list[str]] = []
    for item in report_data["items"]:
        rows.append(
            [
                item["receipt_number"],
                format_date_pe(item["payment_date_obj"]),
                item["client_name"],
                item["client_dni"],
                item.get("plan_name") or "Adelantado",
                METHOD_LABELS_ES.get(item["method"], item["method"]),
                item.get("operation_number") or "-",
                format_currency_pe(item["amount"]),
                "Anulado" if item["is_voided"] else "Válido",
            ]
        )
    summary = [
        f"<b>Total recaudado:</b> {format_currency_pe(report_data['total_amount'])} · <b>Cantidad de pagos:</b> {report_data['count']}"
    ]
    return _build_report_pdf(
        title="Reporte de Pagos",
        subtitle=period_label,
        business_name=business_name,
        headers=headers,
        rows=rows,
        summary_lines=summary,
        is_landscape=True,
    )


def generate_debts_report_pdf(business_name: str, report_data: dict[str, Any], generated_label: str) -> bytes:
    headers = ["Cliente", "DNI", "Celular", "Plan", "Estado", "Vencimiento", "Días atraso", "Deuda pendiente"]
    rows: list[list[str]] = []
    for item in report_data["items"]:
        rows.append(
            [
                item["full_name"],
                item["dni"],
                item["phone"],
                item.get("plan_name") or "-",
                item["subscription_status"],
                format_date_pe(item["end_date_obj"]),
                str(item["days_overdue"]),
                format_currency_pe(item["pending_balance"]),
            ]
        )
    summary = [
        f"<b>Deuda total pendiente:</b> {format_currency_pe(report_data['total_debt'])} · <b>Clientes morosos/con deuda:</b> {report_data['count']}"
    ]
    return _build_report_pdf(
        title="Reporte de Deudas Pendientes",
        subtitle=generated_label,
        business_name=business_name,
        headers=headers,
        rows=rows,
        summary_lines=summary,
        is_landscape=True,
    )


def generate_deliveries_report_pdf(business_name: str, report_data: dict[str, Any], period_label: str) -> bytes:
    headers = ["Fecha", "Cliente", "Zona", "Dirección", "Estado", "Hora entrega", "Motivo / Política"]
    rows: list[list[str]] = []
    for item in report_data["items"]:
        detail_note = item.get("failure_reason") or ""
        if item.get("non_delivery_policy"):
            detail_note = f"{detail_note} ({item['non_delivery_policy']})".strip()
        elif item.get("rescheduled_to_date_obj"):
            detail_note = f"Reprogramada al {format_date_pe(item['rescheduled_to_date_obj'])}"
        rows.append(
            [
                format_date_pe(item["delivery_date_obj"]),
                item["client_name"],
                item["zone"],
                item["address"],
                DELIVERY_STATUS_ES.get(item["status"], item["status"]),
                format_datetime_pe(item["delivered_at_obj"]) if item.get("delivered_at_obj") else "-",
                detail_note or "-",
            ]
        )
    s = report_data["summary"]
    summary = [
        f"<b>Total:</b> {s['total']} · <b>Entregadas:</b> {s['entregada']} · <b>Pendientes:</b> {s['pendiente']} · "
        f"<b>No entregadas:</b> {s['no_entregada']} · <b>Reprogramadas:</b> {s['reprogramada']}"
    ]
    return _build_report_pdf(
        title="Reporte de Entregas",
        subtitle=period_label,
        business_name=business_name,
        headers=headers,
        rows=rows,
        summary_lines=summary,
        is_landscape=True,
    )

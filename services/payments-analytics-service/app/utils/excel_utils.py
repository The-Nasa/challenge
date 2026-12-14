"""Pure OpenPyXL Excel (.xlsx) generator for filterable reports (RF-30)."""
from __future__ import annotations

import io
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app.models import PlatformSettings

HEADER_FILL = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
SUBHEADER_FILL = PatternFill(start_color="EEF2FF", end_color="EEF2FF", fill_type="solid")
TOTAL_FILL = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")
HEADER_FONT = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
TITLE_FONT = Font(name="Calibri", size=13, bold=True, color="0F172A")
BOLD_FONT = Font(name="Calibri", size=10, bold=True, color="0F172A")
THIN_BORDER = Border(
    left=Side(style="thin", color="CBD5E1"),
    right=Side(style="thin", color="CBD5E1"),
    top=Side(style="thin", color="CBD5E1"),
    bottom=Side(style="thin", color="CBD5E1"),
)
SOLES_FORMAT = '"S/ "#,##0.00'

SHEET_NAMES: dict[str, str] = {
    "sales": "Ventas Netas",
    "attendance": "Asistencia Check-In",
    "refunds": "Reembolsos",
}


def generate_report_excel(
    report_type: str,
    generated_at: str,
    summary: dict[str, Any],
    rows: list[dict[str, Any]],
    platform_settings: PlatformSettings,
) -> bytes:
    """Create a valid formatted .xlsx workbook in memory for the requested report."""
    wb = Workbook()
    ws = wb.active
    ws.title = SHEET_NAMES.get(report_type, "Reporte")

    # Title block
    ws["A1"] = f"{platform_settings.business_name} - {ws.title}"
    ws["A1"].font = TITLE_FONT
    ws["A2"] = f"Generado: {generated_at} (America/Lima) | Moneda: Soles (S/)"
    ws["A2"].fill = SUBHEADER_FILL

    columns, money_col_indices = _columns_for_report(report_type)
    header_row = 4

    for col_idx, (title, _key) in enumerate(columns, start=1):
        cell = ws.cell(row=header_row, column=col_idx, value=title)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = THIN_BORDER

    current_row = header_row + 1
    for item in rows:
        for col_idx, (_title, key) in enumerate(columns, start=1):
            value = item.get(key)
            if key == "payment_method" and value:
                value = str(value).upper()
            elif key == "capacity_released" and isinstance(value, bool):
                value = "Sí" if value else "No"
            cell = ws.cell(row=current_row, column=col_idx, value=value)
            cell.border = THIN_BORDER
            if col_idx in money_col_indices and value is not None:
                cell.number_format = SOLES_FORMAT
                cell.alignment = Alignment(horizontal="right")
        current_row += 1

    # Summary totals row
    _write_summary_row(ws, current_row, report_type, summary, len(columns))

    # Auto-fit column widths
    for col_idx in range(1, len(columns) + 1):
        col_letter = get_column_letter(col_idx)
        max_len = 12
        for row_idx in range(header_row, current_row + 1):
            val = ws.cell(row=row_idx, column=col_idx).value
            if val is not None:
                max_len = max(max_len, min(len(str(val)) + 4, 42))
        ws.column_dimensions[col_letter].width = max_len

    ws.freeze_panes = f"A{header_row + 1}"

    output = io.BytesIO()
    wb.save(output)
    return output.getvalue()


def _columns_for_report(report_type: str) -> tuple[list[tuple[str, str]], set[int]]:
    if report_type == "refunds":
        cols = [
            ("Boleta", "receipt_number"),
            ("Orden", "order_code"),
            ("Fecha Reembolso", "refunded_date"),
            ("Evento", "event_title"),
            ("Zona", "zone_name"),
            ("Comprador", "buyer_name"),
            ("Cant.", "quantity"),
            ("Monto Reembolsado (S/)", "amount"),
            ("Método", "payment_method"),
            ("Motivo", "reason"),
            ("Autorizado por", "refunded_by_name"),
            ("Aforo Liberado", "capacity_released"),
        ]
        return cols, {8}

    if report_type == "attendance":
        cols = [
            ("Código Ticket", "ticket_code"),
            ("Evento", "event_title"),
            ("Zona", "zone_name"),
            ("Asistente", "attendee_name"),
            ("DNI", "attendee_dni"),
            ("Estado", "status"),
            ("Fecha Check-In", "checked_in_at"),
            ("Validador", "checked_in_by_name"),
        ]
        return cols, set()

    # Default: sales
    cols = [
        ("Boleta", "receipt_number"),
        ("Orden", "order_code"),
        ("Fecha Pago", "paid_date"),
        ("Evento", "event_title"),
        ("Zona", "zone_name"),
        ("Comprador", "buyer_name"),
        ("Correo", "buyer_email"),
        ("Cant.", "quantity"),
        ("Subtotal (S/)", "subtotal_amount"),
        ("Cupón", "coupon_code"),
        ("Descuento (S/)", "discount_amount"),
        ("Total Neto (S/)", "amount"),
        ("Método", "payment_method"),
        ("Nro. Operación", "operation_number"),
    ]
    return cols, {9, 11, 12}


def _write_summary_row(
    ws: Any,
    row_idx: int,
    report_type: str,
    summary: dict[str, Any],
    total_cols: int,
) -> None:
    ws.cell(row=row_idx, column=1, value="TOTALES")
    if report_type == "sales":
        ws.cell(row=row_idx, column=8, value=summary.get("tickets_sold", 0))
        disc_cell = ws.cell(row=row_idx, column=11, value=summary.get("total_discount", 0.0))
        disc_cell.number_format = SOLES_FORMAT
        net_cell = ws.cell(row=row_idx, column=12, value=summary.get("net_revenue_total", 0.0))
        net_cell.number_format = SOLES_FORMAT
    elif report_type == "refunds":
        ws.cell(row=row_idx, column=7, value=summary.get("tickets_refunded", 0))
        ref_cell = ws.cell(row=row_idx, column=8, value=summary.get("refunds_total_amount", 0.0))
        ref_cell.number_format = SOLES_FORMAT
    elif report_type == "attendance":
        ws.cell(
            row=row_idx,
            column=2,
            value=f"Total: {summary.get('total_records', 0)} | Ingresados: {summary.get('checked_in_count', 0)} | Pendientes: {summary.get('pending_count', 0)}",
        )

    for c in range(1, total_cols + 1):
        cell = ws.cell(row=row_idx, column=c)
        cell.font = BOLD_FONT
        cell.fill = TOTAL_FILL
        cell.border = THIN_BORDER

from __future__ import annotations

from io import BytesIO
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from app.utils.pdf_utils import DELIVERY_STATUS_ES, METHOD_LABELS_ES
from app.utils.time_utils import format_currency_pe, format_date_pe, format_datetime_pe


def _create_styled_workbook(sheet_title: str, title: str, subtitle: str, headers: list[str], rows: list[list[Any]], footer_rows: list[list[Any]] | None = None) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = sheet_title[:31]

    title_font = Font(name="Calibri", size=14, bold=True, color="0F172A")
    sub_font = Font(name="Calibri", size=10, italic=True, color="475569")
    hdr_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    hdr_fill = PatternFill(start_color="0F766E", end_color="0F766E", fill_type="solid")
    total_font = Font(name="Calibri", size=11, bold=True, color="0F172A")

    ws.cell(row=1, column=1, value=title).font = title_font
    ws.cell(row=2, column=1, value=subtitle).font = sub_font

    header_row_idx = 4
    for col_idx, text in enumerate(headers, start=1):
        cell = ws.cell(row=header_row_idx, column=col_idx, value=text)
        cell.font = hdr_font
        cell.fill = hdr_fill
        cell.alignment = Alignment(horizontal="left", vertical="center")

    current_row = header_row_idx + 1
    for row in rows:
        for col_idx, val in enumerate(row, start=1):
            ws.cell(row=current_row, column=col_idx, value=val)
        current_row += 1

    if footer_rows:
        current_row += 1
        for frow in footer_rows:
            for col_idx, val in enumerate(frow, start=1):
                c = ws.cell(row=current_row, column=col_idx, value=val)
                c.font = total_font
            current_row += 1

    # Ajuste automático de ancho de columnas
    for col_idx in range(1, len(headers) + 1):
        max_len = len(str(headers[col_idx - 1]))
        for r in range(header_row_idx + 1, current_row):
            val = ws.cell(row=r, column=col_idx).value
            if val is not None:
                max_len = max(max_len, len(str(val)))
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max_len + 4, 42)

    out = BytesIO()
    wb.save(out)
    return out.getvalue()


def generate_payments_report_xlsx(business_name: str, report_data: dict[str, Any], period_label: str) -> bytes:
    headers = ["Recibo", "Fecha", "Cliente", "DNI", "Plan", "Método", "N° Operación", "Monto (S/)", "Aplicado (S/)", "Saldo a favor (S/)", "Estado"]
    rows = []
    for item in report_data["items"]:
        rows.append(
            [
                item["receipt_number"],
                format_date_pe(item["payment_date_obj"]),
                item["client_name"],
                item["client_dni"],
                item.get("plan_name") or "Adelantado",
                METHOD_LABELS_ES.get(item["method"], item["method"]),
                item.get("operation_number") or "",
                float(item["amount"]),
                float(item["applied_amount"]),
                float(item["credit_generated"]),
                "Anulado" if item["is_voided"] else "Válido",
            ]
        )
    footer = [["TOTAL RECAUDADO", "", "", "", "", "", f"{report_data['count']} pagos", format_currency_pe(report_data["total_amount"])]]
    return _create_styled_workbook(
        sheet_title="Pagos",
        title=f"{business_name} - Reporte de Pagos",
        subtitle=period_label,
        headers=headers,
        rows=rows,
        footer_rows=footer,
    )


def generate_debts_report_xlsx(business_name: str, report_data: dict[str, Any], generated_label: str) -> bytes:
    headers = ["Cliente", "DNI", "Celular", "Plan", "Estado", "Fecha vencimiento", "Días de atraso", "Deuda pendiente (S/)"]
    rows = []
    for item in report_data["items"]:
        rows.append(
            [
                item["full_name"],
                item["dni"],
                item["phone"],
                item.get("plan_name") or "",
                item["subscription_status"],
                format_date_pe(item["end_date_obj"]),
                int(item["days_overdue"]),
                float(item["pending_balance"]),
            ]
        )
    footer = [["TOTAL DEUDA PENDIENTE", "", "", "", "", "", f"{report_data['count']} clientes", format_currency_pe(report_data["total_debt"])]]
    return _create_styled_workbook(
        sheet_title="Deudas",
        title=f"{business_name} - Reporte de Deudas Pendientes",
        subtitle=generated_label,
        headers=headers,
        rows=rows,
        footer_rows=footer,
    )


def generate_deliveries_report_xlsx(business_name: str, report_data: dict[str, Any], period_label: str) -> bytes:
    headers = ["Fecha", "Cliente", "Teléfono", "Zona", "Dirección", "Estado", "Hora de entrega", "Motivo no entrega", "Política", "Reprogramada a"]
    rows = []
    for item in report_data["items"]:
        rows.append(
            [
                format_date_pe(item["delivery_date_obj"]),
                item["client_name"],
                item["client_phone"],
                item["zone"],
                item["address"],
                DELIVERY_STATUS_ES.get(item["status"], item["status"]),
                format_datetime_pe(item["delivered_at_obj"]) if item.get("delivered_at_obj") else "",
                item.get("failure_reason") or "",
                item.get("non_delivery_policy") or "",
                format_date_pe(item["rescheduled_to_date_obj"]) if item.get("rescheduled_to_date_obj") else "",
            ]
        )
    s = report_data["summary"]
    footer = [
        [
            "RESUMEN",
            f"Total: {s['total']}",
            f"Entregadas: {s['entregada']}",
            f"Pendientes: {s['pendiente']}",
            f"No entregadas: {s['no_entregada']}",
            f"Reprogramadas: {s['reprogramada']}",
        ]
    ]
    return _create_styled_workbook(
        sheet_title="Entregas",
        title=f"{business_name} - Reporte de Entregas",
        subtitle=period_label,
        headers=headers,
        rows=rows,
        footer_rows=footer,
    )

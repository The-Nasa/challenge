from __future__ import annotations

from datetime import date
from decimal import Decimal
from urllib.parse import quote

from app.utils.time_utils import format_currency_pe, format_date_pe, to_decimal


def _clean_pe_phone(phone: str) -> str:
    digits = "".join(ch for ch in (phone or "") if ch.isdigit())
    if digits.startswith("51") and len(digits) == 11:
        return digits
    return f"51{digits}"


def build_whatsapp_collection_url(
    phone: str,
    client_name: str,
    business_name: str,
    pending_balance: Decimal,
    plan_name: str,
    end_date: date | None = None,
    days_overdue: int = 0,
) -> str:
    """Construye enlace wa.me prearmado para cobranza (RF-41)."""
    wa_phone = _clean_pe_phone(phone)
    pending = to_decimal(pending_balance)
    parts = [f"Hola {client_name}, le saludamos de {business_name}."]
    if pending > Decimal("0.00"):
        parts.append(
            f"Le recordamos que cuenta con un saldo pendiente de {format_currency_pe(pending)} "
            f"por su plan {plan_name}."
        )
    else:
        parts.append(f"Le recordamos que su plan {plan_name} se encuentra vencido.")

    if end_date is not None:
        parts.append(f"Fecha de vencimiento: {format_date_pe(end_date)}.")
    if days_overdue > 0:
        parts.append(f"Días de atraso: {days_overdue}.")

    parts.append("Por favor, regularice su pago para continuar recibiendo sus entregas diarias. ¡Muchas gracias!")
    message = " ".join(parts)
    return f"https://wa.me/{wa_phone}?text={quote(message)}"


def build_whatsapp_renewal_url(
    phone: str,
    client_name: str,
    business_name: str,
    plan_name: str,
    end_date: date,
    is_expired: bool = False,
) -> str:
    """Construye enlace wa.me prearmado para recordatorio de renovación (RF-42)."""
    wa_phone = _clean_pe_phone(phone)
    date_str = format_date_pe(end_date)
    if is_expired:
        message = (
            f"Hola {client_name}, le saludamos de {business_name}. "
            f"Su suscripción del plan {plan_name} venció el {date_str}. "
            f"¿Desea renovarla para continuar con sus almuerzos? ¡Quedamos atentos!"
        )
    else:
        message = (
            f"Hola {client_name}, le saludamos de {business_name}. "
            f"Le recordamos que su suscripción del plan {plan_name} vence el {date_str}. "
            f"Puede renovarla con anticipación para no interrumpir sus entregas. ¡Muchas gracias!"
        )
    return f"https://wa.me/{wa_phone}?text={quote(message)}"


def build_whatsapp_menu_share_url(
    business_name: str,
    menu_date: date,
    entrada: str,
    plato_fondo: str,
    bebida: str,
    postre: str,
    notes: str = "",
    public_url: str = "",
) -> str:
    """Construye enlace wa.me para compartir el menú del día (RF-33)."""
    lines = [
        f"*{business_name}* - Menú del {format_date_pe(menu_date)}",
        f"• Entrada: {entrada}",
        f"• Plato de fondo: {plato_fondo}",
        f"• Bebida: {bebida}",
        f"• Postre: {postre}",
    ]
    if notes and notes.strip():
        lines.append(f"• Notas: {notes.strip()}")
    if public_url:
        lines.append(f"Ver menú en línea: {public_url.rstrip('/')}/menu-hoy")
    message = "\n".join(lines)
    return f"https://wa.me/?text={quote(message)}"

import re
from urllib.parse import quote

from flask import current_app

from app.schemas import money
from .base import CheckoutResult, PaymentGateway


def normalize_whatsapp_number(raw_number, country_code=""):
    """Renvoie le numéro au format E.164 (sans '+' ni espaces), ou la valeur littérale si non numérique."""
    raw = str(raw_number or "").strip()
    if not raw:
        return ""
    digits = re.sub(r"\D", "", raw)
    if not digits:
        return raw
    if digits.startswith("00"):
        digits = digits[2:]
    digits = digits.lstrip("0")
    code = re.sub(r"\D", "", str(country_code or ""))
    if code and not digits.startswith(code):
        digits = code + digits
    return digits


class ManualGateway(PaymentGateway):
    name = "manual"

    def create_checkout(self, order):
        # Mode de développement uniquement : aucune transaction n'est déclenchée.
        target = normalize_whatsapp_number(
            current_app.config.get("WHATSAPP_NUMBER", ""),
            current_app.config.get("WHATSAPP_COUNTRY_CODE", ""),
        )
        checkout_url = None
        whatsapp_number = None
        status = "not_configured"
        if target:
            whatsapp_number = f"+{target}" if target.isdigit() else target
            message = (
                f"Bonjour NetStore, je souhaite confirmer le paiement de ma commande "
                f"{order.reference} d'un montant de {money(order.total)} {order.currency} "
                f"(Client : {order.customer_name}, {order.city}, {order.country})."
            )
            checkout_url = f"https://wa.me/{target}?text={quote(message)}"
            status = "awaiting_whatsapp"
        return CheckoutResult(
            provider=self.name,
            status=status,
            checkout_url=checkout_url,
            reference=order.reference,
            whatsapp_number=whatsapp_number,
        )

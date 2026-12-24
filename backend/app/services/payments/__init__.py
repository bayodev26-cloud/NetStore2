from flask import current_app

from .manual import ManualGateway


def get_payment_gateway():
    provider = current_app.config.get("PAYMENT_PROVIDER", "manual").lower()
    if provider != "manual":
        raise RuntimeError(
            f"Le prestataire '{provider}' n'est pas encore intégré. Utilisez PAYMENT_PROVIDER=manual."
        )
    return ManualGateway()

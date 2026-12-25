from dataclasses import dataclass


@dataclass
class CheckoutResult:
    provider: str
    status: str
    checkout_url: str | None = None
    reference: str | None = None
    whatsapp_number: str | None = None


class PaymentGateway:
    """Contrat de passerelle. Aucun prestataire réel n'est activé pour le moment."""

    name = "base"

    def create_checkout(self, order):
        raise NotImplementedError

from .base import CheckoutResult, PaymentGateway


class ManualGateway(PaymentGateway):
    name = "manual"

    def create_checkout(self, order):
        # Mode de développement uniquement : aucune transaction n'est déclenchée.
        return CheckoutResult(
            provider=self.name,
            status="not_configured",
            reference=order.reference,
        )

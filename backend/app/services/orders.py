from decimal import Decimal

from sqlalchemy import update

from app.extensions import db
from app.models import Order, OrderItem, Product

ORDER_STATUSES = {"pending_payment", "confirmed", "processing", "shipped", "delivered", "cancelled"}
PAYMENT_STATUSES = {"pending", "paid", "failed", "refunded"}
ALLOWED_TRANSITIONS = {
    "pending_payment": {"confirmed", "cancelled"},
    "confirmed": {"processing", "cancelled"},
    "processing": {"shipped", "cancelled"},
    "shipped": {"delivered"},
    "delivered": set(),
    "cancelled": set(),
}


class OrderValidationError(ValueError):
    pass


def normalize_cart(entries, max_items=50, max_quantity=50):
    if not isinstance(entries, list) or not entries or len(entries) > max_items:
        raise OrderValidationError("Le panier est vide ou contient trop de lignes.")
    quantities = {}
    for row in entries:
        if not isinstance(row, dict):
            raise OrderValidationError("Une ligne du panier est invalide.")
        raw_product_id = row.get("product_id")
        raw_quantity = row.get("quantity")
        if isinstance(raw_product_id, bool) or isinstance(raw_quantity, bool):
            raise OrderValidationError("Identifiant ou quantité de produit invalide.")
        if not isinstance(raw_product_id, (int, str)) or not isinstance(raw_quantity, (int, str)):
            raise OrderValidationError("Identifiant ou quantité de produit invalide.")
        try:
            product_id = int(raw_product_id)
            quantity = int(raw_quantity)
        except (TypeError, ValueError):
            raise OrderValidationError("Identifiant ou quantité de produit invalide.") from None
        if product_id <= 0 or quantity <= 0 or quantity > max_quantity:
            raise OrderValidationError(f"Les quantités doivent être comprises entre 1 et {max_quantity}.")
        quantities[product_id] = quantities.get(product_id, 0) + quantity
        if quantities[product_id] > max_quantity:
            raise OrderValidationError("La quantité demandée dépasse la limite autorisée.")
    return quantities


def reserve_stock_and_add_items(order: Order, quantities: dict[int, int]):
    products = db.session.query(Product).filter(
        Product.id.in_(quantities), Product.is_active.is_(True)
    ).with_for_update().all()
    by_id = {product.id: product for product in products}
    if len(by_id) != len(quantities):
        raise OrderValidationError("Un ou plusieurs produits sont introuvables ou indisponibles.")

    currencies = {product.currency for product in by_id.values()}
    if len(currencies) != 1:
        raise OrderValidationError("Les produits du panier doivent utiliser la même devise.")
    if currencies != {order.currency}:
        raise OrderValidationError(f"Cette boutique accepte uniquement la devise {order.currency}.")

    subtotal = Decimal("0.00")
    for product_id, quantity in quantities.items():
        product = by_id[product_id]
        # Mise à jour atomique : évite qu'une deuxième commande consomme le même stock.
        result = db.session.execute(
            update(Product)
            .where(Product.id == product_id, Product.is_active.is_(True), Product.stock >= quantity)
            .values(stock=Product.stock - quantity)
            .execution_options(synchronize_session=False)
        )
        if result.rowcount != 1:
            raise OrderValidationError(f"Stock insuffisant pour {product.name}.")
        unit_price = Decimal(product.price)
        subtotal += unit_price * quantity
        order.items.append(
            OrderItem(
                product_id=product.id,
                product_name=product.name,
                product_slug=product.slug,
                image_url=product.image_url,
                unit_price=unit_price,
                quantity=quantity,
            )
        )
    return subtotal, next(iter(currencies))


def apply_order_status(order: Order, new_status: str):
    if new_status not in ORDER_STATUSES:
        raise OrderValidationError("Statut de commande inconnu.")
    if new_status == order.status:
        return
    if new_status not in ALLOWED_TRANSITIONS.get(order.status, set()):
        raise OrderValidationError(f"Transition impossible : {order.status} → {new_status}.")
    if new_status != "cancelled" and order.payment_status != "paid":
        raise OrderValidationError("Un paiement confirmé est requis avant de faire avancer la commande.")
    if new_status == "cancelled":
        if order.payment_status == "paid":
            raise OrderValidationError("Remboursez la commande avant de l'annuler.")
        for item in order.items:
            db.session.execute(
                update(Product)
                .where(Product.id == item.product_id)
                .values(stock=Product.stock + item.quantity)
                .execution_options(synchronize_session=False)
            )
    order.status = new_status


def apply_payment_status(order: Order, payment_status: str):
    if payment_status not in PAYMENT_STATUSES:
        raise OrderValidationError("Statut de paiement inconnu.")
    allowed = {
        "pending": {"paid", "failed"},
        "paid": {"refunded"},
        "failed": set(),
        "refunded": set(),
    }
    if payment_status == order.payment_status:
        return
    if payment_status not in allowed.get(order.payment_status, set()):
        raise OrderValidationError(f"Transition de paiement impossible : {order.payment_status} → {payment_status}.")
    if order.status in {"cancelled", "delivered"} and payment_status == "paid":
        raise OrderValidationError("Impossible de marquer cette commande comme payée.")
    order.payment_status = payment_status

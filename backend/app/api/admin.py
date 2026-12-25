from decimal import Decimal, InvalidOperation
import re
import unicodedata

from flask import current_app, jsonify, request
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import InventoryAdjustment, Order, Product
from app.schemas import order_json, product_json
from app.services.orders import apply_order_status, apply_payment_status
from app.utils.auth import admin_required, get_current_user
from app.utils.validators import clean_text
from . import api


def _money(value, field, *, optional=False):
    if value is None and optional:
        return None
    try:
        result = Decimal(str(value)).quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError(f"Montant invalide pour {field}.") from None
    if not result.is_finite() or result < 0 or result > Decimal("9999999999.99"):
        raise ValueError(f"Montant hors limites pour {field}.")
    return result


def _product_values(payload, existing=None):
    if not isinstance(payload, dict):
        raise ValueError("Corps JSON invalide.")
    allowed_fields = {"name", "slug", "category", "description", "price", "compare_at_price", "currency", "image_url", "badge", "stock", "is_active"}
    unknown_fields = set(payload) - allowed_fields
    if unknown_fields:
        raise ValueError("Champs non autorisés : " + ", ".join(sorted(unknown_fields)))
    if existing is not None and not payload:
        raise ValueError("Aucun champ à modifier n'a été fourni.")
    source = existing
    values = {}
    def value(key, default=None):
        return payload[key] if key in payload else (getattr(source, key) if source else default)
    values["name"] = clean_text(value("name"), "nom du produit", 120)
    generated_slug = unicodedata.normalize("NFKD", values["name"]).encode("ascii", "ignore").decode().lower()
    generated_slug = re.sub(r"[^a-z0-9]+", "-", generated_slug).strip("-")
    values["slug"] = clean_text(value("slug", generated_slug), "slug", 140).lower()
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", values["slug"]):
        raise ValueError("Le slug doit utiliser des lettres minuscules ASCII, chiffres et tirets.")
    values["category"] = clean_text(value("category"), "catégorie", 80)
    values["description"] = clean_text(value("description", ""), "description", 10000, required=False)
    values["price"] = _money(value("price"), "prix")
    values["compare_at_price"] = _money(value("compare_at_price"), "ancien prix", optional=True)
    if values["compare_at_price"] is not None and values["compare_at_price"] <= values["price"]:
        raise ValueError("L'ancien prix doit être supérieur au prix actuel.")
    values["currency"] = clean_text(value("currency", current_app.config["STORE_CURRENCY"]), "devise", 3).upper()
    if len(values["currency"]) != 3 or not values["currency"].isascii() or not values["currency"].isalpha():
        raise ValueError("La devise doit être un code de trois lettres.")
    if values["currency"] != current_app.config["STORE_CURRENCY"]:
        raise ValueError(f"Cette boutique utilise la devise {current_app.config['STORE_CURRENCY']}.")
    values["image_url"] = clean_text(value("image_url", ""), "URL de l'image", 500, required=False) or None
    values["badge"] = clean_text(value("badge", ""), "badge", 40, required=False) or None
    stock = value("stock", 0)
    if isinstance(stock, bool) or not isinstance(stock, (int, str)):
        raise ValueError("Le stock doit être un entier.")
    try:
        stock = int(stock)
    except (TypeError, ValueError):
        raise ValueError("Le stock doit être un entier.") from None
    if stock < 0 or stock > 2_000_000_000:
        raise ValueError("Le stock doit être positif ou nul.")
    values["stock"] = stock
    is_active = value("is_active", True)
    if not isinstance(is_active, bool):
        raise ValueError("is_active doit être un booléen.")
    values["is_active"] = is_active
    return values


@api.get("/admin/dashboard")
@admin_required
def dashboard():
    total_products = db.session.scalar(select(func.count(Product.id)).where(Product.is_active.is_(True))) or 0
    total_orders = db.session.scalar(select(func.count(Order.id))) or 0
    pending_orders = db.session.scalar(select(func.count(Order.id)).where(Order.status == "pending_payment")) or 0
    paid_revenue = db.session.scalar(select(func.coalesce(func.sum(Order.total), 0)).where(Order.payment_status == "paid"))
    return jsonify(data={"products": total_products, "orders": total_orders, "pending_orders": pending_orders, "paid_revenue": str(paid_revenue), "currency": current_app.config["STORE_CURRENCY"]})


@api.get("/admin/products")
@admin_required
def admin_products():
    include_inactive = request.args.get("include_inactive", "true").lower() == "true"
    query = select(Product)
    if not include_inactive:
        query = query.where(Product.is_active.is_(True))
    rows = db.session.scalars(query.order_by(Product.id.desc())).all()
    return jsonify(data=[product_json(row) for row in rows])


@api.post("/admin/products")
@admin_required
def create_product():
    try:
        values = _product_values(request.get_json(silent=True) or {})
    except ValueError as exc:
        return jsonify(error={"code": "VALIDATION_ERROR", "message": str(exc)}), 400
    if db.session.scalar(select(Product.id).where(Product.slug == values["slug"])):
        return jsonify(error={"code": "SLUG_EXISTS", "message": "Ce slug est déjà utilisé."}), 409
    product = Product(**values)
    db.session.add(product)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error={"code": "PRODUCT_CONFLICT", "message": "Un produit avec ces informations existe déjà."}), 409
    return jsonify(data=product_json(product)), 201


@api.patch("/admin/products/<int:product_id>")
@admin_required
def update_product(product_id):
    product = db.session.scalar(select(Product).where(Product.id == product_id).with_for_update())
    if product is None:
        return jsonify(error={"code": "PRODUCT_NOT_FOUND", "message": "Produit introuvable."}), 404
    payload = request.get_json(silent=True) or {}
    if isinstance(payload, dict) and "stock" in payload:
        return jsonify(error={"code": "USE_STOCK_ADJUSTMENT", "message": "Utilisez l'endpoint stock-adjustments pour modifier le stock et conserver son historique."}), 400
    try:
        values = _product_values(payload, product)
    except ValueError as exc:
        return jsonify(error={"code": "VALIDATION_ERROR", "message": str(exc)}), 400
    conflict = db.session.scalar(select(Product.id).where(Product.slug == values["slug"], Product.id != product.id))
    if conflict:
        return jsonify(error={"code": "SLUG_EXISTS", "message": "Ce slug est déjà utilisé."}), 409
    for key, value in values.items():
        setattr(product, key, value)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error={"code": "PRODUCT_CONFLICT", "message": "Un produit avec ces informations existe déjà."}), 409
    return jsonify(data=product_json(product))


@api.delete("/admin/products/<int:product_id>")
@admin_required
def deactivate_product(product_id):
    product = db.session.get(Product, product_id)
    if product is None:
        return jsonify(error={"code": "PRODUCT_NOT_FOUND", "message": "Produit introuvable."}), 404
    product.is_active = False
    db.session.commit()
    return jsonify(message="Produit retiré du catalogue.")


@api.post("/admin/products/<int:product_id>/stock-adjustments")
@admin_required
def adjust_stock(product_id):
    product = db.session.scalar(select(Product).where(Product.id == product_id).with_for_update())
    if product is None:
        return jsonify(error={"code": "PRODUCT_NOT_FOUND", "message": "Produit introuvable."}), 404
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return jsonify(error={"code": "INVALID_JSON", "message": "Corps JSON invalide."}), 400
    try:
        if isinstance(payload.get("delta"), bool) or not isinstance(payload.get("delta"), (int, str)):
            raise ValueError("L'ajustement doit être un entier.")
        delta = int(payload.get("delta"))
        reason = clean_text(payload.get("reason"), "motif", 255)
    except (TypeError, ValueError) as exc:
        return jsonify(error={"code": "VALIDATION_ERROR", "message": str(exc) or "Ajustement invalide."}), 400
    if delta == 0:
        return jsonify(error={"code": "VALIDATION_ERROR", "message": "L'ajustement ne peut pas être nul."}), 400
    previous = product.stock
    result = db.session.execute(
        update(Product).where(Product.id == product_id, Product.stock + delta >= 0)
        .values(stock=Product.stock + delta).execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        db.session.rollback()
        return jsonify(error={"code": "INSUFFICIENT_STOCK", "message": "Le stock ne peut pas devenir négatif."}), 409
    adjustment = InventoryAdjustment(
        product_id=product_id, admin_user_id=get_current_user().id, delta=delta,
        previous_stock=previous, new_stock=previous + delta, reason=reason,
    )
    db.session.add(adjustment)
    db.session.commit()
    return jsonify(data={"product_id": product_id, "previous_stock": previous, "new_stock": previous + delta, "delta": delta}), 201


@api.get("/admin/orders")
@admin_required
def admin_orders():
    page = max(request.args.get("page", 1, type=int) or 1, 1)
    per_page = min(max(request.args.get("per_page", 20, type=int) or 20, 1), 100)
    status = request.args.get("status", "").strip()
    query = select(Order)
    if status:
        query = query.where(Order.status == status)
    pagination = db.paginate(query.order_by(Order.created_at.desc()), page=page, per_page=per_page, error_out=False)
    return jsonify(data=[order_json(order, include_customer=True) for order in pagination.items], meta={"page": page, "per_page": per_page, "total": pagination.total, "pages": pagination.pages})


@api.get("/admin/orders/<string:reference>")
@admin_required
def admin_order(reference):
    order = db.session.scalar(select(Order).where(Order.reference == reference))
    if order is None:
        return jsonify(error={"code": "ORDER_NOT_FOUND", "message": "Commande introuvable."}), 404
    return jsonify(data=order_json(order, include_customer=True))


@api.patch("/admin/orders/<string:reference>")
@admin_required
def update_order(reference):
    order = db.session.scalar(select(Order).where(Order.reference == reference).with_for_update())
    if order is None:
        return jsonify(error={"code": "ORDER_NOT_FOUND", "message": "Commande introuvable."}), 404
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict) or not ({"status", "payment_status"} & set(payload)):
        return jsonify(error={"code": "INVALID_JSON", "message": "Fournissez status et/ou payment_status."}), 400
    if set(payload) - {"status", "payment_status"}:
        return jsonify(error={"code": "INVALID_FIELDS", "message": "Champ de commande non autorisé."}), 400
    try:
        if "payment_status" in payload:
            apply_payment_status(order, clean_text(payload["payment_status"], "statut de paiement", 20))
        if "status" in payload:
            apply_order_status(order, clean_text(payload["status"], "statut de commande", 24))
    except ValueError as exc:
        db.session.rollback()
        return jsonify(error={"code": "INVALID_TRANSITION", "message": str(exc)}), 409
    db.session.commit()
    return jsonify(data=order_json(order, include_customer=True))


@api.get("/admin/inventory-adjustments")
@admin_required
def inventory_adjustments():
    rows = db.session.scalars(select(InventoryAdjustment).order_by(InventoryAdjustment.created_at.desc()).limit(100)).all()
    return jsonify(data=[{"id": row.id, "product_id": row.product_id, "product_name": row.product.name,
                         "admin_email": row.admin.email, "delta": row.delta,
                         "previous_stock": row.previous_stock, "new_stock": row.new_stock,
                         "reason": row.reason, "created_at": row.created_at.isoformat()} for row in rows])

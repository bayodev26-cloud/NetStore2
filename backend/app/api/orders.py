import hashlib
import hmac
import secrets
from decimal import Decimal
from uuid import uuid4

from flask import current_app, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db, limiter
from app.models import Order, User
from app.schemas import order_json
from app.services.orders import OrderValidationError, apply_order_status, normalize_cart, reserve_stock_and_add_items
from app.services.payments import get_payment_gateway
from app.utils.validators import clean_text, normalize_email
from . import api


def _customer_from_user(user):
    payload = {"name": user.name, "email": user.email, "phone": user.phone,
               "address": user.address, "city": user.city, "country": user.country,
               "postal_code": "", "note": ""}
    try:
        return {
            "name": clean_text(payload["name"], "nom", 120),
            "email": normalize_email(payload["email"]),
            "phone": clean_text(payload["phone"], "téléphone", 40),
            "address": clean_text(payload["address"], "adresse", 255),
            "city": clean_text(payload["city"], "ville", 100),
            "postal_code": "",
            "country": clean_text(payload["country"], "pays", 80),
            "note": "",
        }
    except ValueError as exc:
        raise ValueError("Complète tes informations de livraison dans ton compte avant de commander.") from exc


@api.post("/orders")
@jwt_required()
@limiter.limit("5 per minute")
def create_order():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error={"code": "INVALID_JSON", "message": "Corps JSON invalide."}), 400

    user = db.session.get(User, int(get_jwt_identity()))
    if user is None or not user.is_active:
        return jsonify(error={"code": "ACCOUNT_UNAVAILABLE", "message": "Compte indisponible."}), 401
    if user.role == "admin":
        return jsonify(error={"code": "ADMIN_CANNOT_ORDER", "message": "Un compte administrateur ne peut pas passer commande."}), 403
    try:
        customer = _customer_from_user(user)
        quantities = normalize_cart(
            payload.get("items"),
            max_items=current_app.config["ORDER_MAX_ITEMS"],
            max_quantity=current_app.config["ORDER_MAX_QUANTITY"],
        )
    except ValueError as exc:
        return jsonify(error={"code": "VALIDATION_ERROR", "message": str(exc)}), 400

    tracking_token = secrets.token_urlsafe(32)
    order = Order(
        reference=f"NS-{uuid4().hex[:12].upper()}",
        tracking_token_hash=hashlib.sha256(tracking_token.encode()).hexdigest(),
        customer_user_id=user.id,
        customer_name=customer["name"], email=customer["email"], phone=customer["phone"],
        address=customer["address"], city=customer["city"], postal_code=customer["postal_code"],
        country=customer["country"], customer_note=customer["note"],
        currency=current_app.config["STORE_CURRENCY"],
        subtotal=Decimal("0.00"), shipping_fee=current_app.config["SHIPPING_FEE"],
        total=Decimal("0.00"), payment_provider=current_app.config["PAYMENT_PROVIDER"],
    )
    try:
        subtotal, currency = reserve_stock_and_add_items(order, quantities)
        order.currency = currency
        order.subtotal = subtotal
        order.total = subtotal + Decimal(order.shipping_fee)
        db.session.add(order)
        db.session.flush()
        gateway = get_payment_gateway()
        checkout = gateway.create_checkout(order)
        order.payment_provider = checkout.provider
        order.payment_reference = checkout.reference
        order.status = "pending_payment"
        db.session.commit()
        return jsonify(
            data=order_json(order),
            tracking_token=tracking_token,
            payment={"provider": checkout.provider, "status": checkout.status, "checkout_url": checkout.checkout_url, "whatsapp_number": checkout.whatsapp_number},
        ), 201
    except OrderValidationError as exc:
        db.session.rollback()
        return jsonify(error={"code": "ORDER_REJECTED", "message": str(exc)}), 409
    except (SQLAlchemyError, RuntimeError):
        db.session.rollback()
        current_app.logger.exception("Échec de création de commande")
        return jsonify(error={"code": "ORDER_FAILED", "message": "Impossible de créer la commande."}), 503


@api.get("/orders/<string:reference>")
@limiter.limit("20 per minute")
def get_order(reference):
    order = db.session.scalar(select(Order).where(Order.reference == reference))
    if order is None:
        return jsonify(error={"code": "ORDER_NOT_FOUND", "message": "Commande introuvable."}), 404
    token = request.headers.get("X-Order-Tracking-Token", "")
    supplied_hash = hashlib.sha256(token.encode()).hexdigest()
    if not token or not hmac.compare_digest(supplied_hash, order.tracking_token_hash):
        return jsonify(error={"code": "TRACKING_TOKEN_REQUIRED", "message": "Jeton de suivi invalide ou absent."}), 403
    return jsonify(data=order_json(order))


@api.get("/account/orders")
@jwt_required()
def my_orders():
    identity = get_jwt_identity()
    user = db.session.get(User, int(identity))
    if user is None or not user.is_active:
        return jsonify(error={"code": "ACCOUNT_UNAVAILABLE", "message": "Compte indisponible."}), 401
    page = max(request.args.get("page", 1, type=int) or 1, 1)
    per_page = min(max(request.args.get("per_page", 10, type=int) or 10, 1), 50)
    pagination = db.paginate(
        select(Order).where(Order.customer_user_id == user.id).order_by(Order.created_at.desc()),
        page=page, per_page=per_page, error_out=False,
    )
    return jsonify(data=[order_json(order) for order in pagination.items], meta={"page": page, "per_page": per_page, "total": pagination.total, "pages": pagination.pages})


@api.get("/account/orders/<string:reference>")
@jwt_required()
def get_my_order(reference):
    identity = get_jwt_identity()
    user = db.session.get(User, int(identity))
    if user is None or not user.is_active:
        return jsonify(error={"code": "ACCOUNT_UNAVAILABLE", "message": "Compte indisponible."}), 401
    order = db.session.scalar(select(Order).where(Order.reference == reference, Order.customer_user_id == user.id))
    if order is None:
        return jsonify(error={"code": "ORDER_NOT_FOUND", "message": "Commande introuvable."}), 404
    return jsonify(data=order_json(order))


@api.post("/account/orders/<string:reference>/cancel")
@jwt_required()
def cancel_my_order(reference):
    identity = get_jwt_identity()
    user = db.session.get(User, int(identity))
    if user is None or not user.is_active:
        return jsonify(error={"code": "ACCOUNT_UNAVAILABLE", "message": "Compte indisponible."}), 401
    order = db.session.scalar(
        select(Order).where(Order.reference == reference, Order.customer_user_id == user.id).with_for_update()
    )
    if order is None:
        return jsonify(error={"code": "ORDER_NOT_FOUND", "message": "Commande introuvable."}), 404
    try:
        apply_order_status(order, "cancelled")
        db.session.commit()
    except OrderValidationError as exc:
        db.session.rollback()
        return jsonify(error={"code": "ORDER_CANNOT_BE_CANCELLED", "message": str(exc)}), 409
    return jsonify(data=order_json(order), message="Commande annulée.")

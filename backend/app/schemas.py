from decimal import Decimal


def money(value) -> str:
    return str(Decimal(value).quantize(Decimal("0.01")))


def product_json(product):
    return {
        "id": product.id,
        "name": product.name,
        "slug": product.slug,
        "category": product.category,
        "description": product.description,
        "price": money(product.price),
        "currency": product.currency,
        "compare_at_price": money(product.compare_at_price) if product.compare_at_price is not None else None,
        "image_url": product.image_url,
        "badge": product.badge,
        "stock": product.stock,
        "is_active": product.is_active,
        "created_at": product.created_at.isoformat() if product.created_at else None,
        "updated_at": product.updated_at.isoformat() if product.updated_at else None,
    }


def order_json(order, *, include_customer=False):
    data = {
        "id": order.id,
        "reference": order.reference,
        "status": order.status,
        "payment_status": order.payment_status,
        "subtotal": money(order.subtotal),
        "shipping_fee": money(order.shipping_fee),
        "total": money(order.total),
        "currency": order.currency,
        "payment_provider": order.payment_provider,
        "created_at": order.created_at.isoformat() if order.created_at else None,
        "items": [
            {
                "product_id": item.product_id,
                "product_name": item.product_name,
                "product_slug": item.product_slug,
                "image_url": item.image_url,
                "unit_price": money(item.unit_price),
                "quantity": item.quantity,
                "line_total": money(item.unit_price * item.quantity),
            }
            for item in order.items
        ],
    }
    if include_customer:
        data["customer"] = {
            "name": order.customer_name,
            "email": order.email,
            "phone": order.phone,
            "address": order.address,
            "city": order.city,
            "postal_code": order.postal_code,
            "country": order.country,
            "note": order.customer_note,
        }
    return data


def user_json(user):
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "phone": user.phone,
        "role": user.role,
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }

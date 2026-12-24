from flask import jsonify, request
from sqlalchemy import or_, select

from app.extensions import db
from app.models import Product
from app.schemas import product_json
from . import api


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


@api.get("/products")
def list_products():
    page = max(request.args.get("page", 1, type=int) or 1, 1)
    per_page = min(max(request.args.get("per_page", 12, type=int) or 12, 1), 50)
    query = select(Product).where(Product.is_active.is_(True))
    category = request.args.get("category", "").strip()[:80]
    search = request.args.get("q", "").strip()[:100]
    sort = request.args.get("sort", "newest")
    if category:
        query = query.where(Product.category == category)
    if search:
        pattern = f"%{_escape_like(search)}%"
        query = query.where(or_(Product.name.ilike(pattern, escape="\\"), Product.description.ilike(pattern, escape="\\")))
    sort_columns = {
        "newest": Product.id.desc(),
        "price_asc": Product.price.asc(),
        "price_desc": Product.price.desc(),
        "name": Product.name.asc(),
    }
    query = query.order_by(sort_columns.get(sort, Product.id.desc()), Product.id.desc())
    pagination = db.paginate(query, page=page, per_page=per_page, error_out=False)
    return jsonify(
        data=[product_json(product) for product in pagination.items],
        meta={"page": page, "per_page": per_page, "total": pagination.total, "pages": pagination.pages},
    )


@api.get("/products/<int:product_id>")
def get_product(product_id):
    product = db.session.scalar(select(Product).where(Product.id == product_id, Product.is_active.is_(True)))
    if product is None:
        return jsonify(error={"code": "PRODUCT_NOT_FOUND", "message": "Produit introuvable."}), 404
    return jsonify(data=product_json(product))


@api.get("/categories")
def categories():
    rows = db.session.execute(
        select(Product.category).where(Product.is_active.is_(True)).distinct().order_by(Product.category)
    ).scalars().all()
    return jsonify(data=rows)

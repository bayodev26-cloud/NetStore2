import json

from flask import jsonify, request
from sqlalchemy import func, select

from app.catalog import SOURCES, UNIVERS, filter_products, sync_catalog
from app.extensions import db
from app.models import CatalogState, Product
from app.schemas import product_json
from . import api


@api.get("/products")
def list_products():
    page = max(request.args.get("page", 1, type=int) or 1, 1)
    per_page = min(max(request.args.get("per_page", 12, type=int) or 12, 1), 100)
    query = select(Product).where(Product.is_active.is_(True))
    category = request.args.get("category", "").strip()[:80]
    search = request.args.get("q", "").strip()[:100]
    source = request.args.get("source", "").strip()[:40]
    sort = request.args.get("sort", "newest")
    if category:
        query = query.where(Product.category == category)
    if source:
        query = query.where(Product.source == source)
    query = filter_products(query, search)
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
        select(Product.category, func.count(Product.id))
        .where(Product.is_active.is_(True))
        .group_by(Product.category)
        .order_by(Product.category)
    ).all()
    return jsonify(data=[{"name": name, "count": count} for name, count in rows])


@api.get("/catalog/sources")
def catalog_sources():
    """Transparence sur les sources gratuites, les taux de change et le dernier import."""
    state = db.session.get(CatalogState, 1)
    counts = dict(db.session.execute(
        select(Product.source, func.count(Product.id)).where(Product.is_active.is_(True)).group_by(Product.source)
    ).all())
    return jsonify(data={
        "sources": [
            {
                **SOURCES[key],
                "products": counts.get(key, 0),
                "details": next(
                    (item for item in json.loads(state.sources_json or "[]") if item.get("id") == key), None
                ) if state else None,
            }
            for key in SOURCES
        ],
        "univers": UNIVERS,
        "fx": json.loads(state.fx_json or "{}") if state else {},
        "last_synced_at": state.last_synced_at.isoformat() if state and state.last_synced_at else None,
        "status": state.status if state else "never",
        "total_in_db": db.session.scalar(select(Product.id).count()),
    })

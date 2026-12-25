from datetime import datetime, timezone

from sqlalchemy import CheckConstraint

from app.extensions import db


class Product(db.Model):
    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint("price >= 0", name="ck_products_price_nonnegative"),
        CheckConstraint("stock >= 0", name="ck_products_stock_nonnegative"),
    )

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, index=True)
    slug = db.Column(db.String(140), unique=True, index=True, nullable=False)
    category = db.Column(db.String(80), nullable=False, index=True)
    description = db.Column(db.Text, nullable=False, default="")
    price = db.Column(db.Numeric(12, 2), nullable=False)
    compare_at_price = db.Column(db.Numeric(12, 2))
    currency = db.Column(db.String(3), nullable=False, default="XOF")
    image_url = db.Column(db.String(500))
    badge = db.Column(db.String(40))
    stock = db.Column(db.Integer, nullable=False, default=0)
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    # Provenance du catalogue externe (API gratuite, prix d'origine et taux de change).
    source = db.Column(db.String(40), index=True)
    source_url = db.Column(db.String(500))
    source_price = db.Column(db.Numeric(12, 2))
    source_currency = db.Column(db.String(3))
    fx_rate = db.Column(db.Numeric(14, 6))
    search_terms = db.Column(db.Text, nullable=False, default="")
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    order_items = db.relationship("OrderItem", back_populates="product", lazy="select")

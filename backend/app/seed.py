from decimal import Decimal

from flask import current_app

from app.extensions import db
from app.models import Product

PRODUCTS = [
    ("SoundPro X1", "audio", "Écouteurs sans fil compacts avec boîtier de charge.", "79.99", 25, "earbuds.svg"),
    ("Active Watch 2", "montres", "Montre connectée avec écran AMOLED.", "149.99", 18, "watch.svg"),
    ("BoomMate", "audio", "Enceinte portable Bluetooth.", "89.99", 14, "speaker.svg"),
    ("GameMax Pro", "accessoires", "Souris gaming précise avec éclairage RGB.", "39.99", 31, "mouse.svg"),
    ("Power Bank 20K", "energie", "Batterie externe 20 000 mAh.", "49.99", 22, "powerbank.svg"),
]


def seed_products():
    for name, category, description, price, stock, image in PRODUCTS:
        slug = name.lower().replace(" ", "-")
        existing = db.session.query(Product.id).filter_by(slug=slug).first()
        if not existing:
            db.session.add(
                Product(
                    name=name, slug=slug, category=category, description=description,
                    price=Decimal(price), stock=stock, currency=current_app.config["STORE_CURRENCY"],
                    image_url=f"/products/{image}",
                )
            )
    db.session.commit()

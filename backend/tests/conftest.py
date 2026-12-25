from decimal import Decimal

import pytest
from app import create_app
from app.extensions import db
from app.models import Product, User


@pytest.fixture()
def app(tmp_path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-secret-key-long-enough-for-hs256-signing",
        "JWT_SECRET_KEY": "test-jwt-secret-key-long-enough-for-hs256-signing",
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'test.db'}",
        "RATELIMIT_STORAGE_URI": "memory://",
        "PAYMENT_PROVIDER": "manual",
        "STORE_CURRENCY": "XOF",
        "SHIPPING_FEE": Decimal("0.00"),
        "FRONTEND_ORIGINS": ["http://localhost:3000"],
    })
    with app.app_context():
        db.create_all()
        db.session.add(Product(name="Test", slug="test", category="demo", description="Produit test", price=Decimal("100.00"), stock=5, currency="XOF"))
        admin = User(name="Admin", email="admin@example.com", role="admin", is_active=True)
        admin.set_password("adminpassword123")
        db.session.add(admin)
        db.session.commit()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def admin_token(client):
    response = client.post("/api/v1/auth/login", json={"email": "admin@example.com", "password": "adminpassword123"})
    return response.json["data"]["access_token"]


@pytest.fixture()
def customer_token(client):
    response = client.post("/api/v1/auth/register", json={
        "name": "Client Test", "email": "client@example.com", "password": "clientpassword123",
        "phone": "+22370000000", "address": "Rue 1", "city": "Bamako", "country": "Mali",
    })
    assert response.status_code == 201
    return response.json["data"]["access_token"]

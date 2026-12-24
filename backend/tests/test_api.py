from app.extensions import db
from app.models import Product


def test_health_checks_database(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json["database"] == "ok"


def test_products_contract_matches_frontend(client):
    response = client.get("/api/v1/products")
    assert response.status_code == 200
    assert response.json["data"][0]["price"] == "100.00"
    assert response.json["data"][0]["slug"] == "test"


def test_register_login_and_me(client):
    registration = client.post("/api/v1/auth/register", json={"name": "Client", "email": "client@example.com", "password": "clientpassword123", "phone": "70000000"})
    assert registration.status_code == 201
    token = registration.json["data"]["access_token"]
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}).json["data"]["email"] == "client@example.com"


def test_registration_does_not_allow_admin_role(client):
    response = client.post("/api/v1/auth/register", json={"name": "Intruder", "email": "intruder@example.com", "password": "securepassword123", "role": "admin"})
    assert response.status_code == 201
    assert response.json["data"]["user"]["role"] == "customer"


def test_order_uses_server_price_and_reserves_stock(client, app):
    response = client.post("/api/v1/orders", json={
        "customer": {"name": "Client Test", "email": "client@example.com", "phone": "70000000", "address": "Rue 1", "city": "Bamako"},
        "items": [{"product_id": 1, "quantity": 2, "price": "0.01"}],
    })
    assert response.status_code == 201
    assert response.json["data"]["total"] == "200.00"
    assert response.json["tracking_token"]
    with app.app_context():
        assert db.session.get(Product, 1).stock == 3


def test_order_tracking_requires_secret_token(client):
    created = client.post("/api/v1/orders", json={
        "customer": {"name": "Client Test", "email": "client@example.com", "phone": "70000000", "address": "Rue 1", "city": "Bamako"},
        "items": [{"product_id": 1, "quantity": 1}],
    })
    reference = created.json["data"]["reference"]
    assert client.get(f"/api/v1/orders/{reference}").status_code == 403
    response = client.get(f"/api/v1/orders/{reference}", headers={"X-Order-Tracking-Token": created.json["tracking_token"]})
    assert response.status_code == 200


def test_insufficient_stock_does_not_create_order_or_decrement(client, app):
    response = client.post("/api/v1/orders", json={
        "customer": {"name": "Client Test", "email": "client@example.com", "phone": "70000000", "address": "Rue 1", "city": "Bamako"},
        "items": [{"product_id": 1, "quantity": 6}],
    })
    assert response.status_code == 409
    with app.app_context():
        assert db.session.get(Product, 1).stock == 5


def test_admin_can_create_and_manage_products(client, admin_token):
    headers = {"Authorization": f"Bearer {admin_token}"}
    created = client.post("/api/v1/admin/products", headers=headers, json={"name": "Phone", "slug": "phone", "category": "mobile", "description": "Phone", "price": "150000", "stock": 4})
    assert created.status_code == 201
    product_id = created.json["data"]["id"]
    updated = client.patch(f"/api/v1/admin/products/{product_id}", headers=headers, json={"price": "140000"})
    assert updated.status_code == 200
    assert updated.json["data"]["price"] == "140000.00"


def test_non_admin_cannot_access_admin_routes(client):
    client.post("/api/v1/auth/register", json={"name": "Client", "email": "client@example.com", "password": "clientpassword123"})
    token = client.post("/api/v1/auth/login", json={"email": "client@example.com", "password": "clientpassword123"}).json["data"]["access_token"]
    response = client.get("/api/v1/admin/dashboard", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 403


def test_logout_revokes_token(client):
    token = client.post("/api/v1/auth/login", json={"email": "admin@example.com", "password": "adminpassword123"}).json["data"]["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.post("/api/v1/auth/logout", headers=headers).status_code == 200
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401


def test_admin_can_process_and_cancel_order_with_restock(client, app, admin_token):
    created = client.post("/api/v1/orders", json={
        "customer": {"name": "Client Test", "email": "client@example.com", "phone": "70000000", "address": "Rue 1", "city": "Bamako"},
        "items": [{"product_id": 1, "quantity": 1}],
    })
    reference = created.json["data"]["reference"]
    headers = {"Authorization": f"Bearer {admin_token}"}

    paid = client.patch(f"/api/v1/admin/orders/{reference}", headers=headers, json={"payment_status": "paid", "status": "confirmed"})
    assert paid.status_code == 200
    cancelled = client.patch(f"/api/v1/admin/orders/{reference}", headers=headers, json={"payment_status": "refunded", "status": "cancelled"})
    assert cancelled.status_code == 200

    with app.app_context():
        assert db.session.get(Product, 1).stock == 5


def test_customer_can_cancel_unpaid_own_order(client, app):
    registered = client.post("/api/v1/auth/register", json={"name": "Client", "email": "owner@example.com", "password": "clientpassword123"})
    token = registered.json["data"]["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    created = client.post("/api/v1/orders", headers=headers, json={
        "customer": {"name": "Client", "email": "owner@example.com", "phone": "70000000", "address": "Rue 1", "city": "Bamako"},
        "items": [{"product_id": 1, "quantity": 1}],
    })
    reference = created.json["data"]["reference"]
    cancelled = client.post(f"/api/v1/account/orders/{reference}/cancel", headers=headers)
    assert cancelled.status_code == 200
    with app.app_context():
        assert db.session.get(Product, 1).stock == 5


def test_public_feedback_is_saved(client, admin_token):
    response = client.post("/api/v1/feedback", json={"design": "Navigation claire", "email": "feedback@example.com"})
    assert response.status_code == 201
    headers = {"Authorization": f"Bearer {admin_token}"}
    listing = client.get("/api/v1/admin/feedback", headers=headers)
    assert listing.status_code == 200
    assert listing.json["data"][0]["design"] == "Navigation claire"

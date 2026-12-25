from app.extensions import db
from app.models import Product


PROFILE = {"name": "Client", "email": "client@example.com", "password": "clientpassword123",
           "phone": "+22370000000", "address": "Rue 1", "city": "Bamako", "country": "Mali"}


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
    registration = client.post("/api/v1/auth/register", json=PROFILE)
    assert registration.status_code == 201
    token = registration.json["data"]["access_token"]
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json["data"]["email"] == "client@example.com"
    assert me.json["data"]["address"] == "Rue 1"
    assert me.json["data"]["city"] == "Bamako"
    assert me.json["data"]["country"] == "Mali"


def test_registration_requires_full_delivery_profile(client):
    for missing in ("phone", "address", "city"):
        payload = {key: value for key, value in PROFILE.items() if key != missing}
        assert client.post("/api/v1/auth/register", json=payload).status_code == 400


def test_one_account_per_person(client, customer_token):
    headers = {"Authorization": f"Bearer {customer_token}"}
    duplicate = client.post("/api/v1/auth/register", json={**PROFILE, "email": "autre@example.com"}, headers=headers)
    assert duplicate.status_code == 409
    same_email = client.post("/api/v1/auth/register", json=PROFILE)
    assert same_email.status_code == 409


def test_one_account_per_phone(client, customer_token):
    duplicate = client.post("/api/v1/auth/register", json={**PROFILE, "email": "autre.telephone@example.com"})
    assert duplicate.status_code == 409
    assert duplicate.json["error"]["code"] == "PHONE_EXISTS"


def test_registration_does_not_allow_admin_role(client):
    response = client.post("/api/v1/auth/register", json={**PROFILE, "email": "intruder@example.com", "role": "admin"})
    assert response.status_code == 201
    assert response.json["data"]["user"]["role"] == "customer"


def test_profile_can_be_updated_once(client, customer_token):
    headers = {"Authorization": f"Bearer {customer_token}"}
    updated = client.patch("/api/v1/auth/me", headers=headers, json={"address": "Avenue 2", "city": "Sikasso"})
    assert updated.status_code == 200
    assert updated.json["data"]["address"] == "Avenue 2"
    assert client.post("/api/v1/auth/logout", headers=headers).status_code == 200
    login = client.post("/api/v1/auth/login", json={"email": "client@example.com", "password": "clientpassword123"})
    assert login.json["data"]["user"]["city"] == "Sikasso"


def test_order_requires_authentication(client):
    response = client.post("/api/v1/orders", json={"items": [{"product_id": 1, "quantity": 1}]})
    assert response.status_code == 401


def test_admin_cannot_place_order(client, admin_token):
    response = client.post("/api/v1/orders", headers={"Authorization": f"Bearer {admin_token}"},
                           json={"items": [{"product_id": 1, "quantity": 1}]})
    assert response.status_code == 403
    assert response.json["error"]["code"] == "ADMIN_CANNOT_ORDER"


def test_order_uses_saved_profile_and_server_price(client, app, customer_token):
    headers = {"Authorization": f"Bearer {customer_token}"}
    response = client.post("/api/v1/orders", headers=headers, json={
        "customer": {"name": "Usurpateur", "address": "Fausse adresse"},
        "items": [{"product_id": 1, "quantity": 2, "price": "0.01"}],
    })
    assert response.status_code == 201
    assert response.json["data"]["total"] == "200.00"
    assert response.json["tracking_token"]
    reference = response.json["data"]["reference"]
    admin = client.post("/api/v1/auth/login", json={"email": "admin@example.com", "password": "adminpassword123"})
    found = client.get(f"/api/v1/admin/orders/{reference}", headers={"Authorization": f"Bearer {admin.json['data']['access_token']}"})
    assert found.json["data"]["customer"]["name"] == "Client Test"
    assert found.json["data"]["customer"]["address"] == "Rue 1"
    assert found.json["data"]["customer"]["country"] == "Mali"
    with app.app_context():
        assert db.session.get(Product, 1).stock == 3


def test_order_tracking_requires_secret_token(client, customer_token):
    created = client.post("/api/v1/orders", headers={"Authorization": f"Bearer {customer_token}"},
                          json={"items": [{"product_id": 1, "quantity": 1}]})
    reference = created.json["data"]["reference"]
    assert client.get(f"/api/v1/orders/{reference}").status_code == 403
    response = client.get(f"/api/v1/orders/{reference}", headers={"X-Order-Tracking-Token": created.json["tracking_token"]})
    assert response.status_code == 200


def test_insufficient_stock_does_not_create_order_or_decrement(client, app, customer_token):
    response = client.post("/api/v1/orders", headers={"Authorization": f"Bearer {customer_token}"},
                           json={"items": [{"product_id": 1, "quantity": 6}]})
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


def test_non_admin_cannot_access_admin_routes(client, customer_token):
    response = client.get("/api/v1/admin/dashboard", headers={"Authorization": f"Bearer {customer_token}"})
    assert response.status_code == 403


def test_logout_revokes_token(client):
    token = client.post("/api/v1/auth/login", json={"email": "admin@example.com", "password": "adminpassword123"}).json["data"]["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.post("/api/v1/auth/logout", headers=headers).status_code == 200
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401


def test_admin_can_process_and_cancel_order_with_restock(client, app, admin_token, customer_token):
    created = client.post("/api/v1/orders", headers={"Authorization": f"Bearer {customer_token}"},
                          json={"items": [{"product_id": 1, "quantity": 1}]})
    reference = created.json["data"]["reference"]
    headers = {"Authorization": f"Bearer {admin_token}"}

    paid = client.patch(f"/api/v1/admin/orders/{reference}", headers=headers, json={"payment_status": "paid", "status": "confirmed"})
    assert paid.status_code == 200
    cancelled = client.patch(f"/api/v1/admin/orders/{reference}", headers=headers, json={"payment_status": "refunded", "status": "cancelled"})
    assert cancelled.status_code == 200

    with app.app_context():
        assert db.session.get(Product, 1).stock == 5


def test_customer_can_cancel_unpaid_own_order(client, app, customer_token):
    headers = {"Authorization": f"Bearer {customer_token}"}
    created = client.post("/api/v1/orders", headers=headers, json={"items": [{"product_id": 1, "quantity": 1}]})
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


def test_order_returns_whatsapp_checkout_when_configured(app, client, customer_token):
    app.config["WHATSAPP_NUMBER"] = "89099561"
    app.config["WHATSAPP_COUNTRY_CODE"] = "223"
    created = client.post("/api/v1/orders", headers={"Authorization": f"Bearer {customer_token}"},
                          json={"items": [{"product_id": 1, "quantity": 1}]})
    assert created.status_code == 201
    payment = created.json["payment"]
    assert payment["status"] == "awaiting_whatsapp"
    assert payment["whatsapp_number"] == "+22389099561"
    assert payment["checkout_url"].startswith("https://wa.me/22389099561?text=")
    assert created.json["data"]["reference"] in payment["checkout_url"]
    assert "Client%20Test" in payment["checkout_url"]


def test_order_supports_literal_whatsapp_placeholder(app, client, customer_token):
    app.config["WHATSAPP_NUMBER"] = "oooooo"
    app.config["WHATSAPP_COUNTRY_CODE"] = ""
    created = client.post("/api/v1/orders", headers={"Authorization": f"Bearer {customer_token}"},
                          json={"items": [{"product_id": 1, "quantity": 1}]})
    assert created.status_code == 201
    assert created.json["payment"]["status"] == "awaiting_whatsapp"
    assert created.json["payment"]["whatsapp_number"] == "oooooo"
    assert created.json["payment"]["checkout_url"].startswith("https://wa.me/oooooo?text=")


def test_admin_can_lookup_order_by_reference(client, admin_token, customer_token):
    created = client.post("/api/v1/orders", headers={"Authorization": f"Bearer {customer_token}"},
                          json={"items": [{"product_id": 1, "quantity": 1}]})
    reference = created.json["data"]["reference"]
    headers = {"Authorization": f"Bearer {admin_token}"}
    found = client.get(f"/api/v1/admin/orders/{reference}", headers=headers)
    assert found.status_code == 200
    assert found.json["data"]["customer"]["name"] == "Client Test"
    assert found.json["data"]["customer"]["country"] == "Mali"
    assert client.get("/api/v1/admin/orders/NS-INCONNUE", headers=headers).status_code == 404

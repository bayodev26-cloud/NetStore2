import re
from datetime import datetime, timezone

from flask import current_app, jsonify, request
from flask_jwt_extended import create_access_token, create_refresh_token, get_jwt, get_jwt_identity, jwt_required
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.extensions import db, limiter
from app.models import TokenBlocklist, User
from app.schemas import user_json
from app.utils.auth import get_current_user
from app.utils.validators import clean_text, normalize_email, validate_password
from . import api


def _phone_digits(phone):
    return re.sub(r"\D", "", str(phone or ""))


def _phone_taken(phone, exclude_id=None):
    digits = _phone_digits(phone)
    if not digits:
        return False
    existing = db.session.execute(select(User.id, User.phone)).all()
    return any(
        user_id != exclude_id and _phone_digits(stored) == digits
        for user_id, stored in existing
    )


def _tokens(user):
    identity = str(user.id)
    claims = {"ver": user.token_version}
    return {
        "access_token": create_access_token(identity=identity, additional_claims=claims),
        "refresh_token": create_refresh_token(identity=identity, additional_claims=claims),
        "token_type": "Bearer",
    }


@api.post("/auth/register")
@jwt_required(optional=True)
@limiter.limit("5 per hour")
def register():
    if get_jwt_identity() is not None:
        return jsonify(error={"code": "ACCOUNT_ALREADY_CONNECTED", "message": "Vous avez déjà un compte : utilisez-le sans en créer un second."}), 409
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return jsonify(error={"code": "INVALID_JSON", "message": "Corps JSON invalide."}), 400
    try:
        name = clean_text(payload.get("name"), "nom", 120)
        email = normalize_email(payload.get("email"))
        password = payload.get("password")
        validate_password(password)
        phone = clean_text(payload.get("phone"), "téléphone", 40)
        address = clean_text(payload.get("address"), "adresse", 255)
        city = clean_text(payload.get("city"), "ville", 100)
        country = clean_text(payload.get("country", current_app.config["STORE_COUNTRY"]), "pays", 80)
    except ValueError as exc:
        return jsonify(error={"code": "VALIDATION_ERROR", "message": str(exc)}), 400
    if db.session.scalar(select(User.id).where(User.email == email)):
        return jsonify(error={"code": "EMAIL_EXISTS", "message": "Cette adresse e-mail est déjà utilisée."}), 409
    if _phone_taken(phone):
        return jsonify(error={"code": "PHONE_EXISTS", "message": "Ce numéro de téléphone est déjà associé à un compte. Connecte-toi plutôt."}), 409
    user = User(name=name, email=email, phone=phone, address=address, city=city,
                country=country, role="customer", is_active=True)
    user.set_password(password)
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error={"code": "EMAIL_EXISTS", "message": "Cette adresse e-mail est déjà utilisée."}), 409
    return jsonify(data={"user": user_json(user), **_tokens(user)}), 201


@api.post("/auth/login")
@limiter.limit("10 per minute")
def login():
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return jsonify(error={"code": "INVALID_JSON", "message": "Corps JSON invalide."}), 400
    try:
        email = normalize_email(payload.get("email"))
    except ValueError:
        email = ""
    password = payload.get("password")
    user = db.session.scalar(select(User).where(User.email == email)) if email else None
    if user is None or not user.is_active or not isinstance(password, str) or not user.check_password(password):
        return jsonify(error={"code": "INVALID_CREDENTIALS", "message": "E-mail ou mot de passe incorrect."}), 401
    return jsonify(data={"user": user_json(user), **_tokens(user)})


@api.post("/auth/refresh")
@jwt_required(refresh=True)
def refresh():
    user = get_current_user()
    if user is None or not user.is_active:
        return jsonify(error={"code": "ACCOUNT_UNAVAILABLE", "message": "Compte indisponible."}), 401
    return jsonify(data={"access_token": create_access_token(identity=str(user.id), additional_claims={"ver": user.token_version}), "token_type": "Bearer"})


@api.get("/auth/me")
@jwt_required()
def me():
    user = get_current_user()
    if user is None or not user.is_active:
        return jsonify(error={"code": "ACCOUNT_UNAVAILABLE", "message": "Compte indisponible."}), 401
    return jsonify(data=user_json(user))


@api.patch("/auth/me")
@jwt_required()
def update_profile():
    user = get_current_user()
    if user is None or not user.is_active:
        return jsonify(error={"code": "ACCOUNT_UNAVAILABLE", "message": "Compte indisponible."}), 401
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict) or not payload:
        return jsonify(error={"code": "INVALID_JSON", "message": "Corps JSON invalide."}), 400
    allowed = {"name", "phone", "address", "city", "country"}
    if set(payload) - allowed:
        return jsonify(error={"code": "INVALID_FIELDS", "message": "Champs non autorisés."}), 400
    limits = {"name": ("nom", 120), "phone": ("téléphone", 40), "address": ("adresse", 255),
              "city": ("ville", 100), "country": ("pays", 80)}
    try:
        cleaned = {}
        for key, (label, length) in limits.items():
            if key in payload:
                cleaned[key] = clean_text(payload[key], label, length)
    except ValueError as exc:
        return jsonify(error={"code": "VALIDATION_ERROR", "message": str(exc)}), 400
    if "phone" in cleaned and _phone_taken(cleaned["phone"], exclude_id=user.id):
        return jsonify(error={"code": "PHONE_EXISTS", "message": "Ce numéro de téléphone est déjà associé à un autre compte."}), 409
    for key, value in cleaned.items():
        setattr(user, key, value)
    db.session.commit()
    return jsonify(data=user_json(user))


@api.post("/auth/logout")
@jwt_required(verify_type=False)
def logout():
    token = get_jwt()
    user = get_current_user()
    if user is not None:
        db.session.merge(
            TokenBlocklist(
                jti=token["jti"],
                token_type=token["type"],
                user_id=user.id,
                expires_at=datetime.fromtimestamp(token["exp"], tz=timezone.utc),
            )
        )
        db.session.commit()
    return jsonify(message="Déconnexion effectuée.")


@api.post("/auth/change-password")
@jwt_required()
@limiter.limit("5 per hour")
def change_password():
    user = get_current_user()
    payload = request.get_json(silent=True) or {}
    if user is None or not isinstance(payload, dict):
        return jsonify(error={"code": "INVALID_REQUEST", "message": "Requête invalide."}), 400
    current = payload.get("current_password")
    new = payload.get("new_password")
    if not isinstance(current, str) or not user.check_password(current):
        return jsonify(error={"code": "INVALID_PASSWORD", "message": "Mot de passe actuel incorrect."}), 400
    try:
        validate_password(new)
    except ValueError as exc:
        return jsonify(error={"code": "VALIDATION_ERROR", "message": str(exc)}), 400
    user.set_password(new)
    user.token_version += 1
    db.session.commit()
    return jsonify(message="Mot de passe modifié. Reconnectez-vous sur vos autres appareils.")

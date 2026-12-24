from datetime import datetime, timezone

from flask import jsonify, request
from flask_jwt_extended import create_access_token, create_refresh_token, get_jwt, jwt_required
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.extensions import db, limiter
from app.models import TokenBlocklist, User
from app.schemas import user_json
from app.utils.auth import get_current_user
from app.utils.validators import clean_text, normalize_email, validate_password
from . import api


def _tokens(user):
    identity = str(user.id)
    claims = {"ver": user.token_version}
    return {
        "access_token": create_access_token(identity=identity, additional_claims=claims),
        "refresh_token": create_refresh_token(identity=identity, additional_claims=claims),
        "token_type": "Bearer",
    }


@api.post("/auth/register")
@limiter.limit("5 per hour")
def register():
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return jsonify(error={"code": "INVALID_JSON", "message": "Corps JSON invalide."}), 400
    try:
        name = clean_text(payload.get("name"), "nom", 120)
        email = normalize_email(payload.get("email"))
        password = payload.get("password")
        validate_password(password)
        phone = clean_text(payload.get("phone", ""), "téléphone", 40, required=False)
    except ValueError as exc:
        return jsonify(error={"code": "VALIDATION_ERROR", "message": str(exc)}), 400
    if db.session.scalar(select(User.id).where(User.email == email)):
        return jsonify(error={"code": "EMAIL_EXISTS", "message": "Cette adresse e-mail est déjà utilisée."}), 409
    user = User(name=name, email=email, phone=phone, role="customer", is_active=True)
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

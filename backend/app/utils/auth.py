from functools import wraps

from flask import jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.extensions import db
from app.models import User


def get_current_user():
    identity = get_jwt_identity()
    try:
        user_id = int(identity)
    except (TypeError, ValueError):
        return None
    return db.session.get(User, user_id)


def admin_required(fn):
    @wraps(fn)
    @jwt_required()
    def wrapper(*args, **kwargs):
        user = get_current_user()
        if user is None or not user.is_active:
            return jsonify(error={"code": "ACCOUNT_UNAVAILABLE", "message": "Compte indisponible."}), 401
        if user.role != "admin":
            return jsonify(error={"code": "FORBIDDEN", "message": "Droits administrateur requis."}), 403
        return fn(*args, **kwargs)
    return wrapper

from flask import jsonify, request
from sqlalchemy import select

from app.extensions import db, limiter
from app.models import Feedback
from app.utils.auth import admin_required
from app.utils.validators import clean_text, normalize_email
from . import api


@api.post("/feedback")
@limiter.limit("5 per hour")
def create_feedback():
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return jsonify(error={"code": "INVALID_JSON", "message": "Corps JSON invalide."}), 400
    try:
        fields = {
            "design": clean_text(payload.get("design", ""), "design", 2000, required=False),
            "security": clean_text(payload.get("security", ""), "sécurité", 2000, required=False),
            "suggestions": clean_text(payload.get("suggestions", ""), "suggestions", 2000, required=False),
        }
        email = normalize_email(payload["email"]) if payload.get("email") else None
    except ValueError as exc:
        return jsonify(error={"code": "VALIDATION_ERROR", "message": str(exc)}), 400
    if not any(fields.values()):
        return jsonify(error={"code": "EMPTY_FEEDBACK", "message": "Ajoutez au moins une remarque."}), 400
    row = Feedback(**fields, email=email)
    db.session.add(row)
    db.session.commit()
    return jsonify(message="Merci pour votre retour.", data={"id": row.id}), 201


@api.get("/admin/feedback")
@admin_required
def list_feedback():
    rows = db.session.scalars(select(Feedback).order_by(Feedback.created_at.desc()).limit(100)).all()
    return jsonify(data=[{"id": row.id, "design": row.design, "security": row.security,
                         "suggestions": row.suggestions, "email": row.email,
                         "created_at": row.created_at.isoformat()} for row in rows])

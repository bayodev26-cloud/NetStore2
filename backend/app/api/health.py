from flask import jsonify
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from . import api


@api.get("/health")
def health():
    try:
        db.session.execute(text("SELECT 1"))
        database = "ok"
    except SQLAlchemyError:
        database = "unavailable"
        return jsonify(status="error", service="netstore-api", database=database), 503
    return jsonify(status="ok", service="netstore-api", database=database, version="v1")

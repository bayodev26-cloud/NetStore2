from flask import Blueprint

api = Blueprint("api", __name__, url_prefix="/api/v1")

from . import admin, auth, feedback, health, orders, products  # noqa: E402,F401

from datetime import datetime, timezone

from app.extensions import db


class CatalogState(db.Model):
    """État de la dernière synchronisation des sources publiques gratuites."""

    __tablename__ = "catalog_state"

    id = db.Column(db.Integer, primary_key=True)
    last_synced_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    status = db.Column(db.String(20), nullable=False, default="never")
    sources_json = db.Column(db.Text, nullable=False, default="[]")
    fx_json = db.Column(db.Text, nullable=False, default="{}")

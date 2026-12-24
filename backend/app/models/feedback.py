from datetime import datetime, timezone

from app.extensions import db


class Feedback(db.Model):
    __tablename__ = "feedback"

    id = db.Column(db.Integer, primary_key=True)
    design = db.Column(db.String(2000))
    security = db.Column(db.String(2000))
    suggestions = db.Column(db.String(2000))
    email = db.Column(db.String(254))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc), index=True)

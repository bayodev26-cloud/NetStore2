from pathlib import Path
from uuid import uuid4

import click
from flask import Flask, g, jsonify
from flask_cors import CORS
from sqlalchemy import select

from .config import get_config, validate_config
from .extensions import db, jwt, limiter, migrate


def _json_error(code: str, message: str, status: int):
    return jsonify(error={"code": code, "message": message}), status


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    app.config.from_object(get_config())
    if test_config:
        app.config.update(test_config)

    validate_config(app)

    origins = app.config["FRONTEND_ORIGINS"]
    if isinstance(origins, str):
        origins = [value.strip() for value in origins.split(",") if value.strip()]
    else:
        origins = list(origins)
    # En développement, autoriser aussi localhost / 127.0.0.1 et les IP du LAN
    # afin que la boutique et l'espace admin fonctionnent depuis le téléphone.
    if app.debug:
        origins.append(
            r"^https?://(localhost|127\.0\.0\.1|192\.168\.\d{1,3}\.\d{1,3}|"
            r"10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})(:\d+)?$"
        )

    CORS(app, resources={r"/api/*": {"origins": origins}}, supports_credentials=False)
    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    limiter.storage_uri = app.config["RATELIMIT_STORAGE_URI"]
    limiter.init_app(app)

    @app.before_request
    def assign_request_id():
        g.request_id = str(uuid4())

    @app.after_request
    def security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Cache-Control", "no-store" if response.mimetype == "application/json" else "no-cache")
        response.headers.setdefault("X-Request-ID", getattr(g, "request_id", ""))
        return response

    @app.errorhandler(404)
    def not_found(_error):
        return _json_error("NOT_FOUND", "Ressource introuvable.", 404)

    @app.errorhandler(405)
    def method_not_allowed(_error):
        return _json_error("METHOD_NOT_ALLOWED", "Méthode HTTP non autorisée.", 405)

    @app.errorhandler(413)
    def too_large(_error):
        return _json_error("PAYLOAD_TOO_LARGE", "Requête trop volumineuse.", 413)

    @app.errorhandler(429)
    def too_many_requests(_error):
        return _json_error("RATE_LIMITED", "Trop de requêtes. Réessayez plus tard.", 429)

    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        app.logger.error("Erreur interne non gérée : %s", error)
        return _json_error("INTERNAL_SERVER_ERROR", "Une erreur interne est survenue.", 500)

    @jwt.token_in_blocklist_loader
    def token_is_revoked(_jwt_header, jwt_payload):
        from .models import TokenBlocklist, User
        if db.session.get(TokenBlocklist, jwt_payload["jti"]) is not None:
            return True
        try:
            user = db.session.get(User, int(jwt_payload["sub"]))
        except (TypeError, ValueError):
            return True
        return user is None or not user.is_active or jwt_payload.get("ver", 0) != user.token_version

    @jwt.unauthorized_loader
    def missing_token(_reason):
        return _json_error("AUTHENTICATION_REQUIRED", "Authentification requise.", 401)

    @jwt.invalid_token_loader
    def invalid_token(_reason):
        return _json_error("INVALID_TOKEN", "Jeton invalide.", 401)

    @jwt.expired_token_loader
    def expired_token(_jwt_header, _jwt_payload):
        return _json_error("TOKEN_EXPIRED", "Jeton expiré. Veuillez vous reconnecter.", 401)

    @jwt.revoked_token_loader
    def revoked_token(_jwt_header, _jwt_payload):
        return _json_error("TOKEN_REVOKED", "Ce jeton a été révoqué.", 401)

    from . import models  # noqa: F401
    from .api import api
    app.register_blueprint(api)
    _register_cli_commands(app)
    return app


def _register_cli_commands(app):
    @app.cli.command("seed")
    @click.option("--force", is_flag=True, help="Force une nouvelle synchronisation des sources.")
    def seed_command(force):
        """Synchronise le catalogue depuis les API publiques gratuites."""
        from .catalog import CatalogError, sync_catalog
        with app.app_context():
            try:
                result = sync_catalog(force=force)
            except CatalogError as exc:
                raise click.ClickException(str(exc)) from exc
        click.echo(
            f"Catalogue : {result['imported']} produits synchronisés, "
            f"{result['total_in_db']} au total (statut : {result['status']})."
        )

    @app.cli.command("create-admin")
    @click.option("--email", prompt=True, help="Adresse e-mail de l'administrateur")
    @click.option("--name", prompt="Nom de l'administrateur")
    @click.password_option(confirmation_prompt=True)
    def create_admin_command(email, name, password):
        """Crée un compte administrateur ou promeut un compte existant."""
        from .models import User
        from .utils.validators import normalize_email, validate_password
        try:
            email = normalize_email(email)
            validate_password(password)
        except ValueError as exc:
            raise click.ClickException(str(exc)) from exc
        with app.app_context():
            user = db.session.scalar(select(User).where(User.email == email))
            if user is None:
                user = User(name=name.strip(), email=email, role="admin", is_active=True)
                user.set_password(password)
                db.session.add(user)
            else:
                user.role = "admin"
                user.is_active = True
                user.set_password(password)
                user.token_version += 1
            db.session.commit()
        click.echo(f"Compte administrateur prêt : {email}")

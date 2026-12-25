"""Configuration par environnement de NetStore.

APP_ENV accepte development, testing ou production. Les valeurs peuvent être
fournies par l'environnement du processus ou par backend/.env.<APP_ENV>.
"""

import os
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
APP_ENV = os.getenv("APP_ENV", "development").strip().lower()
if APP_ENV not in {"development", "testing", "production"}:
    raise RuntimeError("APP_ENV doit être development, testing ou production.")

# Les variables déjà exportées par le système ont priorité sur le fichier .env.
load_dotenv(BACKEND_DIR / f".env.{APP_ENV}", override=False)


def _decimal_env(name: str, default: str) -> Decimal:
    try:
        value = Decimal(os.getenv(name, default))
        if not value.is_finite() or value < 0:
            raise ValueError
        return value.quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError) as exc:
        raise RuntimeError(f"{name} doit être un montant décimal positif ou nul.") from exc


class BaseConfig:
    SECRET_KEY = os.getenv("SECRET_KEY", "")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY") or SECRET_KEY
    JWT_ACCESS_TOKEN_EXPIRES = int(os.getenv("JWT_ACCESS_TOKEN_MINUTES", "30")) * 60
    JWT_REFRESH_TOKEN_EXPIRES = int(os.getenv("JWT_REFRESH_TOKEN_DAYS", "30")) * 24 * 60 * 60
    JWT_TOKEN_LOCATION = ["headers"]
    JWT_HEADER_NAME = "Authorization"
    JWT_HEADER_TYPE = "Bearer"
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:///netstore.sqlite3")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}
    RATELIMIT_STORAGE_URI = os.getenv("RATELIMIT_STORAGE_URI", "memory://")
    MAX_CONTENT_LENGTH = int(os.getenv("MAX_CONTENT_LENGTH", str(1 * 1024 * 1024)))
    JSON_SORT_KEYS = False
    DEBUG = False
    TESTING = False
    FRONTEND_ORIGINS = os.getenv("FRONTEND_ORIGINS", "http://localhost:3000")
    STORE_CURRENCY = os.getenv("STORE_CURRENCY", "XOF").upper()
    STORE_COUNTRY = os.getenv("STORE_COUNTRY", "Mali")
    SHIPPING_FEE = _decimal_env("SHIPPING_FEE", "0.00")
    PAYMENT_PROVIDER = os.getenv("PAYMENT_PROVIDER", "manual")
    WHATSAPP_NUMBER = os.getenv("WHATSAPP_NUMBER", "")
    WHATSAPP_COUNTRY_CODE = re.sub(r"\D", "", os.getenv("WHATSAPP_COUNTRY_CODE", "223"))
    ORDER_MAX_ITEMS = int(os.getenv("ORDER_MAX_ITEMS", "50"))
    ORDER_MAX_QUANTITY = int(os.getenv("ORDER_MAX_QUANTITY", "50"))


class DevelopmentConfig(BaseConfig):
    DEBUG = os.getenv("FLASK_DEBUG", "1") == "1"


class TestingConfig(BaseConfig):
    TESTING = True
    DEBUG = False
    SECRET_KEY = os.getenv("SECRET_KEY", "netstore-testing-secret-key-at-least-32-chars")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "netstore-testing-jwt-secret-key-at-least-32-chars")
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:///:memory:")
    RATELIMIT_STORAGE_URI = "memory://"
    WTF_CSRF_ENABLED = False


class ProductionConfig(BaseConfig):
    DEBUG = False
    SESSION_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    PREFERRED_URL_SCHEME = "https"
    RATELIMIT_STORAGE_URI = os.getenv("RATELIMIT_STORAGE_URI", "redis://localhost:6379/0")


CONFIG_BY_ENV = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}


def get_config():
    """Retourne la classe de configuration correspondant à APP_ENV."""
    return CONFIG_BY_ENV[APP_ENV]


def validate_config(app) -> None:
    """Échoue tôt si une configuration de production est dangereuse."""
    currency = app.config.get("STORE_CURRENCY", "")
    if len(currency) != 3 or not currency.isascii() or not currency.isalpha():
        raise RuntimeError("STORE_CURRENCY doit être un code de devise de trois lettres, par exemple XOF.")

    if app.config.get("TESTING"):
        return

    if not app.config.get("SECRET_KEY") or not app.config.get("JWT_SECRET_KEY"):
        raise RuntimeError("SECRET_KEY et JWT_SECRET_KEY doivent être définies dans backend/.env.<APP_ENV>.")

    if app.config.get("ENVIRONMENT") == "production" or APP_ENV == "production":
        if len(app.config["SECRET_KEY"]) < 32 or len(app.config["JWT_SECRET_KEY"]) < 32:
            raise RuntimeError("Les secrets de production doivent contenir au moins 32 caractères.")
        if app.config.get("DEBUG"):
            raise RuntimeError("Le mode DEBUG doit être désactivé en production.")
        database_uri = app.config.get("SQLALCHEMY_DATABASE_URI", "")
        if not database_uri.startswith(("postgresql://", "postgresql+psycopg://")):
            raise RuntimeError("Configurez PostgreSQL pour l'environnement de production.")
        if app.config.get("RATELIMIT_STORAGE_URI", "").startswith("memory://"):
            raise RuntimeError("Utilisez Redis pour le rate limiting en production.")

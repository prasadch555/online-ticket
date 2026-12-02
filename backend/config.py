"""Application configuration loaded from environment variables."""

import os
from datetime import timedelta
from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ENV_PATH = os.path.join(BASE_DIR, ".env")
load_dotenv(ENV_PATH)


class Config:
    """Central Flask & database configuration."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-change-me-in-production-voyagehub-secret")
    FLASK_ENV = os.environ.get("FLASK_ENV", "development")
    DEBUG = os.environ.get("FLASK_DEBUG", "True").lower() in ("true", "1", "yes")
    PORT = int(os.environ.get("PORT", "5000"))

    # MongoDB
    MONGO_URI = os.environ.get("MONGO_URI", "mongodb://localhost:27017/")
    MONGO_DB_NAME = os.environ.get("MONGO_DB_NAME", "multi_mode_travel_db")
    USE_MONGOMOCK_FALLBACK = os.environ.get("USE_MONGOMOCK_FALLBACK", "false").lower() in (
        "true",
        "1",
        "yes",
    )

    # Session & Cookie Security
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "false").lower() in (
        "true",
        "1",
        "yes",
    )
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)

    # Admin bootstrap credentials
    DEFAULT_ADMIN_EMAIL = os.environ.get("DEFAULT_ADMIN_EMAIL", "admin@voyagehub.local")
    DEFAULT_ADMIN_PASSWORD = os.environ.get("DEFAULT_ADMIN_PASSWORD", "Admin@12345")

    # Payment Gateway (optional test mode credentials)
    PAYMENT_GATEWAY_MODE = os.environ.get("PAYMENT_GATEWAY_MODE", "auto").lower()
    RAZORPAY_KEY_ID = os.environ.get("RAZORPAY_KEY_ID", "").strip()
    RAZORPAY_KEY_SECRET = os.environ.get("RAZORPAY_KEY_SECRET", "").strip()
    STRIPE_SECRET_KEY = os.environ.get("STRIPE_SECRET_KEY", "").strip()
    STRIPE_PUBLISHABLE_KEY = os.environ.get("STRIPE_PUBLISHABLE_KEY", "").strip()

    FRONTEND_DIR = os.path.join(BASE_DIR, "frontend")

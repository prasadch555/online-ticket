"""CSRF token generation and validation for Flask sessions."""

import hmac
import secrets
from functools import wraps
from flask import jsonify, request, session


CSRF_SESSION_KEY = "_csrf_token"


def get_csrf_token() -> str:
    """Get or generate a per-session CSRF token."""
    token = session.get(CSRF_SESSION_KEY)
    if not token:
        token = secrets.token_urlsafe(32)
        session[CSRF_SESSION_KEY] = token
    return token


def validate_csrf_token() -> bool:
    """Validate incoming CSRF token from header, JSON body, or form data."""
    expected = session.get(CSRF_SESSION_KEY)
    if not expected:
        return False

    provided = request.headers.get("X-CSRF-Token")
    if not provided and request.is_json:
        data = request.get_json(silent=True) or {}
        provided = data.get("csrf_token")
    if not provided:
        provided = request.form.get("csrf_token")

    if not provided or not isinstance(provided, str):
        return False
    return hmac.compare_digest(expected, provided)


def csrf_protect(fn):
    """Decorator to enforce CSRF validation on mutating routes."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            if not validate_csrf_token():
                return (
                    jsonify(
                        {
                            "success": False,
                            "error": "Invalid or missing CSRF token. Refresh the page and try again.",
                        }
                    ),
                    403,
                )
        return fn(*args, **kwargs)

    return wrapper

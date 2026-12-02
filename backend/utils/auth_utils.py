"""Authentication and role-based authorization decorators."""

from functools import wraps
from flask import jsonify, session


def get_current_user():
    """Return active session user dictionary or None."""
    user_id = session.get("user_id")
    role = session.get("role")
    if not user_id or not role:
        return None
    return {
        "user_id": user_id,
        "role": role,
        "email": session.get("email"),
        "full_name": session.get("full_name"),
    }


def login_required(fn):
    """Require any authenticated user (passenger or admin)."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id") or not session.get("role"):
            return jsonify({"success": False, "error": "Authentication required."}), 401
        return fn(*args, **kwargs)

    return wrapper


def passenger_required(fn):
    """Require an authenticated passenger session."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            return jsonify({"success": False, "error": "Please log in as a passenger."}), 401
        if session.get("role") != "passenger":
            return jsonify({"success": False, "error": "Passenger access required."}), 403
        return fn(*args, **kwargs)

    return wrapper


def admin_required(fn):
    """Require an authenticated administrator session."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            return jsonify({"success": False, "error": "Administrator login required."}), 401
        if session.get("role") != "admin":
            return jsonify({"success": False, "error": "Administrator privileges required."}), 403
        return fn(*args, **kwargs)

    return wrapper

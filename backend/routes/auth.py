"""Authentication & session REST endpoints for passengers and administrators."""

from datetime import datetime, timezone
from flask import Blueprint, jsonify, request, session
from pymongo.errors import DuplicateKeyError
from werkzeug.security import check_password_hash, generate_password_hash
from backend.database import get_db
from backend.utils.auth_utils import get_current_user
from backend.utils.csrf import csrf_protect, get_csrf_token
from backend.utils.validators import (
    clean_str,
    is_valid_email,
    is_valid_phone,
    normalize_email,
    validate_password,
)

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.get("/csrf")
def fetch_csrf():
    """Return a session-bound CSRF token."""
    token = get_csrf_token()
    return jsonify({"success": True, "csrf_token": token})


@auth_bp.get("/me")
def me():
    """Return current authenticated user and fresh CSRF token."""
    user = get_current_user()
    token = get_csrf_token()
    return jsonify({"success": True, "authenticated": user is not None, "user": user, "csrf_token": token})


@auth_bp.post("/register")
@csrf_protect
def register_passenger():
    """Register a new passenger account with unique email validation and hashed password."""
    data = request.get_json(silent=True) or {}
    full_name = clean_str(data.get("full_name"), 120)
    email = normalize_email(data.get("email", ""))
    phone = clean_str(data.get("phone"), 20)
    city = clean_str(data.get("city"), 80)
    password = data.get("password") or ""
    confirm_password = data.get("confirm_password") or ""

    if len(full_name) < 2:
        return jsonify({"success": False, "error": "Full name must be at least 2 characters."}), 400
    if not is_valid_email(email):
        return jsonify({"success": False, "error": "Please provide a valid email address."}), 400
    if not is_valid_phone(phone):
        return jsonify({"success": False, "error": "Please provide a valid phone number."}), 400
    pw_err = validate_password(password)
    if pw_err:
        return jsonify({"success": False, "error": pw_err}), 400
    if confirm_password and password != confirm_password:
        return jsonify({"success": False, "error": "Passwords do not match."}), 400

    db = get_db()
    if db.passengers.find_one({"email": email}):
        return jsonify({"success": False, "error": "An account with this email already exists."}), 409

    now_iso = datetime.now(timezone.utc).isoformat()
    doc = {
        "full_name": full_name,
        "email": email,
        "phone": phone,
        "city": city,
        "password_hash": generate_password_hash(password),
        "status": "active",
        "role": "passenger",
        "created_at": now_iso,
        "updated_at": now_iso,
    }
    try:
        res = db.passengers.insert_one(doc)
    except DuplicateKeyError:
        return jsonify({"success": False, "error": "An account with this email already exists."}), 409

    # Auto-login after successful registration
    csrf_tok = get_csrf_token()
    session.clear()
    session["_csrf_token"] = csrf_tok
    session.permanent = True
    session["user_id"] = str(res.inserted_id)
    session["role"] = "passenger"
    session["email"] = email
    session["full_name"] = full_name

    return (
        jsonify(
            {
                "success": True,
                "message": "Registration successful.",
                "user": {
                    "user_id": str(res.inserted_id),
                    "role": "passenger",
                    "email": email,
                    "full_name": full_name,
                },
            }
        ),
        201,
    )


@auth_bp.post("/login")
@csrf_protect
def login_passenger():
    """Authenticate a passenger and establish a Flask session."""
    data = request.get_json(silent=True) or {}
    email = normalize_email(data.get("email", ""))
    password = data.get("password") or ""

    if not is_valid_email(email) or not password:
        return jsonify({"success": False, "error": "Valid email and password are required."}), 400

    db = get_db()
    passenger = db.passengers.find_one({"email": email})
    if not passenger or not check_password_hash(passenger.get("password_hash", ""), password):
        return jsonify({"success": False, "error": "Invalid email or password."}), 401

    if passenger.get("status", "active") != "active":
        return (
            jsonify(
                {
                    "success": False,
                    "error": "Your passenger account is suspended. Please contact support.",
                }
            ),
            403,
        )

    csrf_tok = get_csrf_token()
    session.clear()
    session["_csrf_token"] = csrf_tok
    session.permanent = True
    session["user_id"] = str(passenger["_id"])
    session["role"] = "passenger"
    session["email"] = passenger["email"]
    session["full_name"] = passenger["full_name"]

    return jsonify(
        {
            "success": True,
            "message": "Login successful.",
            "user": {
                "user_id": str(passenger["_id"]),
                "role": "passenger",
                "email": passenger["email"],
                "full_name": passenger["full_name"],
            },
        }
    )


@auth_bp.post("/admin/login")
@csrf_protect
def login_admin():
    """Separate administrator authentication endpoint."""
    data = request.get_json(silent=True) or {}
    email = normalize_email(data.get("email", ""))
    password = data.get("password") or ""

    if not is_valid_email(email) or not password:
        return jsonify({"success": False, "error": "Admin email and password are required."}), 400

    db = get_db()
    admin = db.administrators.find_one({"email": email})
    if not admin or not check_password_hash(admin.get("password_hash", ""), password):
        return jsonify({"success": False, "error": "Invalid administrator credentials."}), 401

    csrf_tok = get_csrf_token()
    session.clear()
    session["_csrf_token"] = csrf_tok
    session.permanent = True
    session["user_id"] = str(admin["_id"])
    session["role"] = "admin"
    session["email"] = admin["email"]
    session["full_name"] = admin.get("full_name", "Administrator")

    return jsonify(
        {
            "success": True,
            "message": "Administrator login successful.",
            "user": {
                "user_id": str(admin["_id"]),
                "role": "admin",
                "email": admin["email"],
                "full_name": admin.get("full_name", "Administrator"),
            },
        }
    )


@auth_bp.post("/logout")
@csrf_protect
def logout():
    """Terminate the active user session cleanly."""
    session.clear()
    new_csrf = get_csrf_token()
    return jsonify({"success": True, "message": "Logged out successfully.", "csrf_token": new_csrf})

"""Passenger profile, password update, and dashboard REST endpoints."""

from datetime import datetime, timezone
from flask import Blueprint, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash
from backend.database import get_db, serialize_doc, to_object_id
from backend.utils.auth_utils import passenger_required
from backend.utils.csrf import csrf_protect
from backend.utils.validators import clean_str, is_valid_phone, validate_password

passenger_bp = Blueprint("passenger", __name__, url_prefix="/api/passenger")


@passenger_bp.get("/profile")
@passenger_required
def get_profile():
    """Return authenticated passenger profile without password hash."""
    db = get_db()
    oid = to_object_id(session["user_id"])
    doc = db.passengers.find_one({"_id": oid}, {"password_hash": 0})
    if not doc:
        return jsonify({"success": False, "error": "Passenger account not found."}), 404
    return jsonify({"success": True, "profile": serialize_doc(doc)})


@passenger_bp.put("/profile")
@passenger_required
@csrf_protect
def update_profile():
    """Update passenger profile details (name, phone, city)."""
    data = request.get_json(silent=True) or {}
    full_name = clean_str(data.get("full_name"), 120)
    phone = clean_str(data.get("phone"), 20)
    city = clean_str(data.get("city"), 80)

    if len(full_name) < 2:
        return jsonify({"success": False, "error": "Full name must be at least 2 characters."}), 400
    if not is_valid_phone(phone):
        return jsonify({"success": False, "error": "Please enter a valid phone number."}), 400

    db = get_db()
    oid = to_object_id(session["user_id"])
    now_iso = datetime.now(timezone.utc).isoformat()
    db.passengers.update_one(
        {"_id": oid},
        {"$set": {"full_name": full_name, "phone": phone, "city": city, "updated_at": now_iso}},
    )
    session["full_name"] = full_name
    updated = db.passengers.find_one({"_id": oid}, {"password_hash": 0})
    return jsonify(
        {"success": True, "message": "Profile updated successfully.", "profile": serialize_doc(updated)}
    )


@passenger_bp.put("/password")
@passenger_required
@csrf_protect
def change_password():
    """Verify current password and update with a new hashed password."""
    data = request.get_json(silent=True) or {}
    current_password = data.get("current_password") or ""
    new_password = data.get("new_password") or ""
    confirm_password = data.get("confirm_password") or ""

    if not current_password:
        return jsonify({"success": False, "error": "Current password is required."}), 400
    pw_err = validate_password(new_password)
    if pw_err:
        return jsonify({"success": False, "error": pw_err}), 400
    if new_password != confirm_password:
        return jsonify({"success": False, "error": "New passwords do not match."}), 400

    db = get_db()
    oid = to_object_id(session["user_id"])
    passenger = db.passengers.find_one({"_id": oid})
    if not passenger or not check_password_hash(passenger.get("password_hash", ""), current_password):
        return jsonify({"success": False, "error": "Current password is incorrect."}), 400

    db.passengers.update_one(
        {"_id": oid},
        {
            "$set": {
                "password_hash": generate_password_hash(new_password),
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }
        },
    )
    return jsonify({"success": True, "message": "Password changed successfully."})


@passenger_bp.get("/dashboard")
@passenger_required
def passenger_dashboard():
    """Return booking counts and recent bookings for the passenger dashboard."""
    db = get_db()
    pid = session["user_id"]
    today_str = datetime.now().strftime("%Y-%m-%d")

    bookings = list(db.bookings.find({"passenger_id": pid}).sort("created_at", -1))
    total = len(bookings)
    cancelled = sum(1 for b in bookings if b.get("booking_status") == "Cancelled")
    upcoming = sum(
        1
        for b in bookings
        if b.get("booking_status") != "Cancelled"
        and (b.get("journey_details", {}).get("date") or "") >= today_str
    )
    total_spent = sum(
        float(b.get("total_amount", 0))
        for b in bookings
        if b.get("booking_status") == "Confirmed"
    )

    return jsonify(
        {
            "success": True,
            "stats": {
                "total_bookings": total,
                "upcoming_journeys": upcoming,
                "cancelled_bookings": cancelled,
                "total_spent": round(total_spent, 2),
            },
            "recent_bookings": serialize_doc(bookings[:6]),
        }
    )

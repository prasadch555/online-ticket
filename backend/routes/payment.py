"""Payment gateway status, order creation, and verification REST endpoints."""

from flask import Blueprint, jsonify, request, session
from backend.database import get_db, serialize_doc
from backend.services.booking_service import release_inventory_for_booking
from backend.services.payment_service import (
    create_payment_order,
    get_gateway_status,
    verify_and_record_payment,
)
from backend.utils.auth_utils import passenger_required
from backend.utils.csrf import csrf_protect

payment_bp = Blueprint("payment", __name__, url_prefix="/api/payments")


@payment_bp.get("/gateway-status")
def gateway_status():
    """Return whether test payment gateway keys exist or simulated demo mode is active."""
    return jsonify({"success": True, **get_gateway_status()})


@payment_bp.post("/create-order")
@passenger_required
@csrf_protect
def create_order():
    """Create a payment order for a pending booking."""
    data = request.get_json(silent=True) or {}
    booking_id = (data.get("booking_id") or "").strip()
    payment_method = (data.get("payment_method") or "").strip()

    db = get_db()
    booking = db.bookings.find_one({"booking_id": booking_id, "passenger_id": session["user_id"]})
    if not booking:
        return jsonify({"success": False, "error": "Booking not found."}), 404
    if booking.get("booking_status") == "Confirmed":
        return jsonify({"success": False, "error": "Booking is already paid and confirmed."}), 400
    if booking.get("booking_status") == "Cancelled":
        return jsonify({"success": False, "error": "Cannot pay for a cancelled booking."}), 400

    order, err = create_payment_order(booking, payment_method)
    if err:
        return jsonify({"success": False, "error": err}), 400
    return jsonify({"success": True, "order": order})


@payment_bp.post("/verify")
@passenger_required
@csrf_protect
def verify_payment():
    """Verify payment via test gateway or simulated demo workflow."""
    data = request.get_json(silent=True) or {}
    booking_id = (data.get("booking_id") or "").strip()
    db = get_db()

    booking = db.bookings.find_one({"booking_id": booking_id, "passenger_id": session["user_id"]})
    if not booking:
        return jsonify({"success": False, "error": "Booking not found."}), 404
    if booking.get("booking_status") == "Confirmed":
        return jsonify({"success": False, "error": "Booking is already confirmed."}), 400
    if booking.get("booking_status") == "Cancelled":
        return jsonify({"success": False, "error": "Booking is cancelled."}), 400

    payment_doc, err, code = verify_and_record_payment(db, booking, session["user_id"], data)
    if err:
        if code == 402:
            # Release inventory if payment explicitly failed
            release_inventory_for_booking(db, booking)
        return (
            jsonify(
                {
                    "success": False,
                    "error": err,
                    "payment": serialize_doc(payment_doc),
                }
            ),
            code,
        )

    updated_booking = db.bookings.find_one({"booking_id": booking_id})
    return jsonify(
        {
            "success": True,
            "message": "Payment processed and booking confirmed.",
            "payment": serialize_doc(payment_doc),
            "booking": serialize_doc(updated_booking),
        }
    )

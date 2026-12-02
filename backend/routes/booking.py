"""Centralized booking creation, history, cancellation, and PDF ticket download."""

from datetime import datetime, timezone
from flask import Blueprint, Response, jsonify, request, session
from backend.database import get_db, serialize_doc
from backend.services.booking_service import (
    allocate_inventory_and_create_booking,
    release_inventory_for_booking,
)
from backend.services.pdf_service import generate_ticket_pdf
from backend.utils.auth_utils import login_required, passenger_required
from backend.utils.csrf import csrf_protect

booking_bp = Blueprint("booking", __name__, url_prefix="/api/bookings")


@booking_bp.post("")
@passenger_required
@csrf_protect
def create_booking():
    """Create a pending booking after atomically reserving seats/rooms."""
    data = request.get_json(silent=True) or {}
    db = get_db()
    from backend.database import to_object_id

    passenger = db.passengers.find_one({"_id": to_object_id(session["user_id"])})
    if not passenger:
        return jsonify({"success": False, "error": "Passenger account not found."}), 404

    booking_doc, err, code = allocate_inventory_and_create_booking(db, passenger, data)
    if err:
        return jsonify({"success": False, "error": err}), code

    return (
        jsonify(
            {
                "success": True,
                "message": "Seats/rooms reserved. Proceed to payment.",
                "booking": serialize_doc(booking_doc),
            }
        ),
        201,
    )


@booking_bp.get("")
@passenger_required
def list_my_bookings():
    """Return bookings for the logged-in passenger, optionally filtered by category."""
    db = get_db()
    pid = session["user_id"]
    filter_type = (request.args.get("filter") or "all").strip().lower()
    service_type = (request.args.get("service_type") or "").strip().lower()
    today_str = datetime.now().strftime("%Y-%m-%d")

    query: dict = {"passenger_id": pid}
    if service_type in ("bus", "train", "flight", "hotel"):
        query["service_type"] = service_type

    all_bookings = list(db.bookings.find(query).sort("created_at", -1))

    if filter_type == "upcoming":
        items = [
            b
            for b in all_bookings
            if b.get("booking_status") != "Cancelled"
            and (b.get("journey_details", {}).get("date") or "") >= today_str
        ]
    elif filter_type == "past":
        items = [
            b
            for b in all_bookings
            if b.get("booking_status") != "Cancelled"
            and (b.get("journey_details", {}).get("date") or "") < today_str
        ]
    elif filter_type == "cancelled":
        items = [b for b in all_bookings if b.get("booking_status") == "Cancelled"]
    else:
        items = all_bookings

    return jsonify({"success": True, "count": len(items), "bookings": serialize_doc(items)})


@booking_bp.get("/<booking_id>")
@login_required
def get_booking_detail(booking_id: str):
    """Fetch a single booking (owner passenger or admin only)."""
    db = get_db()
    booking = db.bookings.find_one({"booking_id": booking_id})
    if not booking:
        return jsonify({"success": False, "error": "Booking not found."}), 404

    if session.get("role") != "admin" and booking.get("passenger_id") != session.get("user_id"):
        return jsonify({"success": False, "error": "Unauthorized access to this booking."}), 403

    payment = db.payments.find_one({"booking_id": booking_id})
    return jsonify(
        {
            "success": True,
            "booking": serialize_doc(booking),
            "payment": serialize_doc(payment),
        }
    )


@booking_bp.post("/<booking_id>/cancel")
@passenger_required
@csrf_protect
def cancel_my_booking(booking_id: str):
    """Cancel a booking owned by the logged-in passenger and release seats/rooms."""
    db = get_db()
    booking = db.bookings.find_one({"booking_id": booking_id, "passenger_id": session["user_id"]})
    if not booking:
        return jsonify({"success": False, "error": "Booking not found."}), 404

    if booking.get("booking_status") == "Cancelled":
        return jsonify({"success": False, "error": "Booking is already cancelled."}), 400

    release_inventory_for_booking(db, booking)
    now_iso = datetime.now(timezone.utc).isoformat()
    new_pay_status = (
        "Refund Initiated (Demo)"
        if "Paid" in (booking.get("payment_status") or "")
        or "Verified" in (booking.get("payment_status") or "")
        else "Cancelled"
    )

    db.bookings.update_one(
        {"booking_id": booking_id},
        {
            "$set": {
                "booking_status": "Cancelled",
                "payment_status": new_pay_status,
                "updated_at": now_iso,
            }
        },
    )
    updated = db.bookings.find_one({"booking_id": booking_id})
    return jsonify(
        {
            "success": True,
            "message": "Booking cancelled and seats/rooms released.",
            "booking": serialize_doc(updated),
        }
    )


@booking_bp.get("/<booking_id>/ticket")
@login_required
def download_ticket_pdf(booking_id: str):
    """Generate and stream a downloadable PDF e-ticket."""
    db = get_db()
    booking = db.bookings.find_one({"booking_id": booking_id})
    if not booking:
        return jsonify({"success": False, "error": "Booking not found."}), 404

    if session.get("role") != "admin" and booking.get("passenger_id") != session.get("user_id"):
        return jsonify({"success": False, "error": "Unauthorized to download this ticket."}), 403

    payment = db.payments.find_one({"booking_id": booking_id})
    pdf_bytes = generate_ticket_pdf(booking, payment)
    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="VoyageHub_Ticket_{booking_id}.pdf"'
        },
    )

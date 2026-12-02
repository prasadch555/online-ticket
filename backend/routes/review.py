"""Passenger reviews REST endpoints."""

from datetime import datetime, timezone
from flask import Blueprint, jsonify, request, session
from backend.database import get_db, serialize_doc
from backend.utils.auth_utils import passenger_required
from backend.utils.csrf import csrf_protect
from backend.utils.validators import clean_str

review_bp = Blueprint("review", __name__, url_prefix="/api/reviews")


@review_bp.get("")
def list_reviews():
    """List reviews optionally filtered by service_type and service_id."""
    db = get_db()
    query: dict = {}
    stype = (request.args.get("service_type") or "").strip().lower()
    sid = (request.args.get("service_id") or "").strip()
    if stype:
        query["service_type"] = stype
    if sid:
        query["service_id"] = sid
    items = list(db.reviews.find(query).sort("created_at", -1).limit(30))
    return jsonify({"success": True, "reviews": serialize_doc(items)})


@review_bp.post("")
@passenger_required
@csrf_protect
def create_review():
    """Allow logged-in passenger to submit a review."""
    data = request.get_json(silent=True) or {}
    service_type = (data.get("service_type") or "").strip().lower()
    service_id = clean_str(data.get("service_id"), 60)
    comment = clean_str(data.get("comment"), 500)
    try:
        rating = int(data.get("rating", 5))
    except (ValueError, TypeError):
        rating = 0

    if service_type not in ("bus", "train", "flight", "hotel"):
        return jsonify({"success": False, "error": "Invalid service type."}), 400
    if rating < 1 or rating > 5:
        return jsonify({"success": False, "error": "Rating must be between 1 and 5."}), 400
    if len(comment) < 5:
        return jsonify({"success": False, "error": "Comment must be at least 5 characters."}), 400

    db = get_db()
    doc = {
        "service_type": service_type,
        "service_id": service_id,
        "passenger_id": session["user_id"],
        "passenger_name": session.get("full_name", "Passenger"),
        "rating": rating,
        "comment": comment,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    res = db.reviews.insert_one(doc)
    doc["_id"] = res.inserted_id
    return jsonify({"success": True, "review": serialize_doc(doc)}), 201

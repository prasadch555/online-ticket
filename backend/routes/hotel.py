"""Hotel search, room comparison, and availability REST endpoints."""

import re
from flask import Blueprint, jsonify, request
from backend.database import get_db, serialize_doc, to_object_id

hotel_bp = Blueprint("hotel", __name__, url_prefix="/api/hotels")


@hotel_bp.get("/meta")
def hotel_meta():
    """Return available destinations and facilities."""
    db = get_db()
    destinations = sorted(db.hotels.distinct("destination"))
    return jsonify({"success": True, "destinations": destinations})


@hotel_bp.get("/search")
def search_hotels():
    """Search hotels by destination, room count, rating, facility, and price sort."""
    db = get_db()
    destination = (request.args.get("destination") or "").strip()
    rooms = request.args.get("rooms", default=1, type=int) or 1
    min_rating = request.args.get("min_rating", type=float)
    facility = (request.args.get("facility") or "").strip()
    sort_by = (request.args.get("sort") or "price_asc").strip().lower()

    query: dict = {
        "room_types": {"$elemMatch": {"available_rooms": {"$gte": max(1, rooms)}}}
    }
    if destination:
        query["destination"] = {"$regex": re.escape(destination), "$options": "i"}
    if min_rating is not None:
        query["rating"] = {"$gte": min_rating}
    if facility:
        query["facilities"] = {"$regex": re.escape(facility), "$options": "i"}

    hotels = list(db.hotels.find(query))

    def min_price(h):
        return min((float(r.get("price_per_night", 0)) for r in h.get("room_types", [])), default=0)

    if sort_by == "price_asc":
        hotels.sort(key=min_price)
    elif sort_by == "price_desc":
        hotels.sort(key=min_price, reverse=True)
    elif sort_by == "rating_desc":
        hotels.sort(key=lambda h: float(h.get("rating", 0)), reverse=True)

    return jsonify(
        {
            "success": True,
            "is_demo_inventory": True,
            "count": len(hotels),
            "hotels": serialize_doc(hotels),
        }
    )


@hotel_bp.get("/<hotel_id>")
def get_hotel_detail(hotel_id: str):
    """Fetch single hotel details with room types."""
    db = get_db()
    oid = to_object_id(hotel_id)
    if not oid:
        return jsonify({"success": False, "error": "Invalid hotel ID."}), 400
    hotel = db.hotels.find_one({"_id": oid})
    if not hotel:
        return jsonify({"success": False, "error": "Hotel not found."}), 404
    return jsonify({"success": True, "hotel": serialize_doc(hotel)})

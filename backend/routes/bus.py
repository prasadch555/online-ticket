"""Bus search, filtering, and seat-map REST endpoints."""

import re
from flask import Blueprint, jsonify, request
from backend.database import get_db, serialize_doc, to_object_id

bus_bp = Blueprint("bus", __name__, url_prefix="/api/buses")


@bus_bp.get("/meta")
def bus_meta():
    """Return distinct cities and operators for search autocomplete."""
    db = get_db()
    from_cities = sorted(db.buses.distinct("from_city"))
    to_cities = sorted(db.buses.distinct("to_city"))
    cities = sorted(set(from_cities) | set(to_cities))
    return jsonify({"success": True, "cities": cities})


@bus_bp.get("/search")
def search_buses():
    """Search buses with route, date, seat availability, and multi-criteria filters."""
    db = get_db()
    from_city = (request.args.get("from") or "").strip()
    to_city = (request.args.get("to") or "").strip()
    journey_date = (request.args.get("date") or "").strip()
    passengers = request.args.get("passengers", default=1, type=int) or 1

    ac_filter = (request.args.get("ac") or "").strip().lower()  # ac | non_ac
    seat_style = (request.args.get("seat_style") or "").strip().lower()  # sleeper | seater
    time_slot = (request.args.get("departure_slot") or "").strip().lower()  # morning|afternoon|evening|night
    min_rating = request.args.get("min_rating", type=float)
    sort_by = (request.args.get("sort") or "price_asc").strip().lower()

    query: dict = {"available_seats": {"$gte": max(1, passengers)}}
    if from_city:
        query["from_city"] = {"$regex": f"^{re.escape(from_city)}$", "$options": "i"}
    if to_city:
        query["to_city"] = {"$regex": f"^{re.escape(to_city)}$", "$options": "i"}
    if journey_date:
        query["journey_date"] = journey_date

    if ac_filter == "ac":
        query["is_ac"] = True
    elif ac_filter == "non_ac":
        query["is_ac"] = False

    if seat_style in ("sleeper", "seater"):
        query["seat_style"] = {"$regex": f"^{seat_style}$", "$options": "i"}

    if min_rating is not None:
        query["rating"] = {"$gte": min_rating}

    sort_spec = [("price", 1)]
    if sort_by == "price_desc":
        sort_spec = [("price", -1)]
    elif sort_by == "rating_desc":
        sort_spec = [("rating", -1)]
    elif sort_by == "departure_asc":
        sort_spec = [("departure_time", 1)]

    results = list(db.buses.find(query).sort(sort_spec))

    # Optional departure time slot filter
    if time_slot in ("morning", "afternoon", "evening", "night"):
        filtered = []
        for b in results:
            try:
                hr = int(str(b.get("departure_time", "00:00")).split(":")[0])
            except ValueError:
                hr = 0
            if time_slot == "morning" and 6 <= hr < 12:
                filtered.append(b)
            elif time_slot == "afternoon" and 12 <= hr < 17:
                filtered.append(b)
            elif time_slot == "evening" and 17 <= hr < 21:
                filtered.append(b)
            elif time_slot == "night" and (hr >= 21 or hr < 6):
                filtered.append(b)
        results = filtered

    return jsonify(
        {
            "success": True,
            "is_demo_inventory": True,
            "count": len(results),
            "buses": serialize_doc(results),
        }
    )


@bus_bp.get("/<bus_id>")
def get_bus_detail(bus_id: str):
    """Return single bus record including seat layout and booked seats."""
    db = get_db()
    oid = to_object_id(bus_id)
    if not oid:
        return jsonify({"success": False, "error": "Invalid bus ID."}), 400
    bus = db.buses.find_one({"_id": oid})
    if not bus:
        return jsonify({"success": False, "error": "Bus not found."}), 404
    return jsonify({"success": True, "bus": serialize_doc(bus)})

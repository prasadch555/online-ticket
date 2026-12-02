"""Flight search, filtering, sorting, and detail REST endpoints."""

import re
from flask import Blueprint, jsonify, request
from backend.database import get_db, serialize_doc, to_object_id

flight_bp = Blueprint("flight", __name__, url_prefix="/api/flights")


@flight_bp.get("/meta")
def flight_meta():
    """Return available departure/arrival cities and airlines."""
    db = get_db()
    deps = db.flights.distinct("departure_city")
    arrs = db.flights.distinct("arrival_city")
    airlines = sorted(db.flights.distinct("airline"))
    return jsonify(
        {
            "success": True,
            "cities": sorted(set(deps) | set(arrs)),
            "airlines": airlines,
        }
    )


@flight_bp.get("/search")
def search_flights():
    """Search sample flights by route, date, passengers, class, airline, and price sort."""
    db = get_db()
    dep_city = (request.args.get("departure_city") or "").strip()
    arr_city = (request.args.get("arrival_city") or "").strip()
    dep_date = (request.args.get("departure_date") or "").strip()
    travel_class = (request.args.get("travel_class") or "Economy").strip()
    passengers = request.args.get("passengers", default=1, type=int) or 1
    airline = (request.args.get("airline") or "").strip()
    stops = (request.args.get("stops") or "").strip()
    sort_by = (request.args.get("sort") or "price_asc").strip().lower()

    query: dict = {}
    if dep_city:
        query["departure_city"] = {"$regex": f"^{re.escape(dep_city)}$", "$options": "i"}
    if arr_city:
        query["arrival_city"] = {"$regex": f"^{re.escape(arr_city)}$", "$options": "i"}
    if dep_date:
        query["$or"] = [{"runs_daily": True}, {"departure_date": dep_date}]
    if airline:
        query["airline"] = {"$regex": re.escape(airline), "$options": "i"}
    if stops:
        query["stops"] = {"$regex": f"^{re.escape(stops)}$", "$options": "i"}

    query[f"classes.{travel_class}.available_seats"] = {"$gte": max(1, passengers)}

    flights = list(db.flights.find(query))

    def class_fare(fl):
        return float((fl.get("classes") or {}).get(travel_class, {}).get("fare", 0))

    if sort_by == "price_asc":
        flights.sort(key=class_fare)
    elif sort_by == "price_desc":
        flights.sort(key=class_fare, reverse=True)
    elif sort_by == "departure_asc":
        flights.sort(key=lambda f: f.get("departure_time", ""))

    return jsonify(
        {
            "success": True,
            "is_demo_inventory": True,
            "travel_class": travel_class,
            "count": len(flights),
            "flights": serialize_doc(flights),
        }
    )


@flight_bp.get("/<flight_id>")
def get_flight_detail(flight_id: str):
    """Fetch a single demonstration flight record."""
    db = get_db()
    oid = to_object_id(flight_id)
    if not oid:
        return jsonify({"success": False, "error": "Invalid flight ID."}), 400
    flight = db.flights.find_one({"_id": oid})
    if not flight:
        return jsonify({"success": False, "error": "Flight not found."}), 404
    return jsonify({"success": True, "flight": serialize_doc(flight)})

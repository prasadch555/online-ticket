"""Train search and schedule REST endpoints (clearly labelled demonstration data)."""

import re
from flask import Blueprint, jsonify, request
from backend.database import get_db, serialize_doc, to_object_id

train_bp = Blueprint("train", __name__, url_prefix="/api/trains")


@train_bp.get("/meta")
def train_meta():
    """Return available demonstration stations."""
    db = get_db()
    sources = db.trains.distinct("source_station")
    dests = db.trains.distinct("destination_station")
    stations = sorted(set(sources) | set(dests))
    return jsonify({"success": True, "stations": stations})


@train_bp.get("/search")
def search_trains():
    """Search sample train schedules by station, date, and travel class."""
    db = get_db()
    source = (request.args.get("source") or "").strip()
    destination = (request.args.get("destination") or "").strip()
    journey_date = (request.args.get("date") or "").strip()
    travel_class = (request.args.get("travel_class") or "").strip()
    sort_by = (request.args.get("sort") or "departure_asc").strip().lower()

    query: dict = {}
    if source:
        query["source_station"] = {"$regex": f"^{re.escape(source)}$", "$options": "i"}
    if destination:
        query["destination_station"] = {"$regex": f"^{re.escape(destination)}$", "$options": "i"}
    if journey_date:
        query["$or"] = [{"runs_daily": True}, {"journey_date": journey_date}]
    if travel_class:
        query[f"classes.{travel_class}.available_seats"] = {"$gte": 1}

    trains = list(db.trains.find(query).sort([("departure_time", 1)]))

    if sort_by == "price_asc":
        trains.sort(
            key=lambda t: min((c.get("fare", 0) for c in (t.get("classes") or {}).values()), default=0)
        )
    elif sort_by == "price_desc":
        trains.sort(
            key=lambda t: min((c.get("fare", 0) for c in (t.get("classes") or {}).values()), default=0),
            reverse=True,
        )

    return jsonify(
        {
            "success": True,
            "is_demo_inventory": True,
            "disclaimer": "Sample demonstration railway inventory only (no live railway reservation API connected).",
            "count": len(trains),
            "trains": serialize_doc(trains),
        }
    )


@train_bp.get("/<train_id>")
def get_train_detail(train_id: str):
    """Fetch a single demonstration train schedule."""
    db = get_db()
    oid = to_object_id(train_id)
    if not oid:
        return jsonify({"success": False, "error": "Invalid train ID."}), 400
    train = db.trains.find_one({"_id": oid})
    if not train:
        return jsonify({"success": False, "error": "Train not found."}), 404
    return jsonify({"success": True, "train": serialize_doc(train)})

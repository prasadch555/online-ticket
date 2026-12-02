"""Administrator dashboard, reports, inventory CRUD, and booking/passenger management."""

import re
from collections import defaultdict
from datetime import datetime, timezone
from flask import Blueprint, jsonify, request
from pymongo.errors import DuplicateKeyError
from backend.database import get_db, serialize_doc, to_object_id
from backend.seed import _seat_layout_24_sleeper, _seat_layout_32
from backend.services.booking_service import release_inventory_for_booking
from backend.utils.auth_utils import admin_required
from backend.utils.csrf import csrf_protect
from backend.utils.validators import clean_str, is_valid_phone

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


@admin_bp.get("/dashboard")
@admin_required
def admin_dashboard():
    """Return real-time MongoDB metrics for the administrator dashboard."""
    db = get_db()
    total_passengers = db.passengers.count_documents({})
    total_bookings = db.bookings.count_documents({})
    bus_bookings = db.bookings.count_documents({"service_type": "bus"})
    train_bookings = db.bookings.count_documents({"service_type": "train"})
    flight_bookings = db.bookings.count_documents({"service_type": "flight"})
    hotel_reservations = db.bookings.count_documents({"service_type": "hotel"})

    # Separate real gateway-verified payments from simulated demonstration payments
    verified_revenue = 0.0
    simulated_revenue = 0.0
    for pay in db.payments.find({}):
        amt = float(pay.get("amount", 0))
        if pay.get("is_gateway_verified") is True and pay.get("status") == "Verified (Test Gateway)":
            verified_revenue += amt
        elif pay.get("status") == "Simulated Paid (Demo Mode)":
            simulated_revenue += amt

    recent = list(db.bookings.find({}).sort("created_at", -1).limit(10))

    return jsonify(
        {
            "success": True,
            "metrics": {
                "total_passengers": total_passengers,
                "total_bookings": total_bookings,
                "bus_bookings": bus_bookings,
                "train_bookings": train_bookings,
                "flight_bookings": flight_bookings,
                "hotel_reservations": hotel_reservations,
                "verified_payment_revenue": round(verified_revenue, 2),
                "simulated_demo_revenue": round(simulated_revenue, 2),
            },
            "recent_bookings": serialize_doc(recent),
        }
    )


@admin_bp.get("/reports")
@admin_required
def admin_reports():
    """Aggregate daily, monthly, service-wise, and payment revenue statistics."""
    db = get_db()
    daily = defaultdict(lambda: {"count": 0, "amount": 0.0})
    monthly = defaultdict(lambda: {"count": 0, "amount": 0.0})
    service_stats = {
        s: {"count": 0, "confirmed": 0, "cancelled": 0, "amount": 0.0}
        for s in ("bus", "train", "flight", "hotel")
    }

    for b in db.bookings.find({}):
        created = str(b.get("created_at", ""))[:10] or "unknown"
        month = created[:7] if len(created) >= 7 else "unknown"
        amt = float(b.get("total_amount", 0))
        stype = b.get("service_type", "bus")
        bstatus = b.get("booking_status", "")

        daily[created]["count"] += 1
        monthly[month]["count"] += 1
        if bstatus == "Confirmed":
            daily[created]["amount"] = round(daily[created]["amount"] + amt, 2)
            monthly[month]["amount"] = round(monthly[month]["amount"] + amt, 2)

        if stype in service_stats:
            service_stats[stype]["count"] += 1
            if bstatus == "Confirmed":
                service_stats[stype]["confirmed"] += 1
                service_stats[stype]["amount"] = round(service_stats[stype]["amount"] + amt, 2)
            elif bstatus == "Cancelled":
                service_stats[stype]["cancelled"] += 1

    verified_rev = 0.0
    simulated_rev = 0.0
    for p in db.payments.find({}):
        amt = float(p.get("amount", 0))
        if p.get("is_gateway_verified") is True:
            verified_rev += amt
        elif p.get("status") == "Simulated Paid (Demo Mode)":
            simulated_rev += amt

    daily_list = [{"date": k, **v} for k, v in sorted(daily.items(), reverse=True)[:14]]
    monthly_list = [{"month": k, **v} for k, v in sorted(monthly.items(), reverse=True)[:12]]

    return jsonify(
        {
            "success": True,
            "daily_bookings": daily_list,
            "monthly_bookings": monthly_list,
            "service_stats": service_stats,
            "verified_payment_revenue": round(verified_rev, 2),
            "simulated_demo_revenue": round(simulated_rev, 2),
        }
    )


# ---------------- PASSENGER MANAGEMENT ----------------
@admin_bp.get("/passengers")
@admin_required
def admin_list_passengers():
    db = get_db()
    q = (request.args.get("q") or "").strip()
    query: dict = {}
    if q:
        rx = {"$regex": re.escape(q), "$options": "i"}
        query["$or"] = [{"full_name": rx}, {"email": rx}, {"phone": rx}, {"city": rx}]
    users = list(db.passengers.find(query, {"password_hash": 0}).sort("created_at", -1))
    return jsonify({"success": True, "passengers": serialize_doc(users)})


@admin_bp.put("/passengers/<pid>")
@admin_required
@csrf_protect
def admin_update_passenger(pid: str):
    db = get_db()
    oid = to_object_id(pid)
    if not oid:
        return jsonify({"success": False, "error": "Invalid passenger ID."}), 400
    data = request.get_json(silent=True) or {}
    updates = {"updated_at": datetime.now(timezone.utc).isoformat()}
    if "full_name" in data:
        name = clean_str(data.get("full_name"), 120)
        if len(name) < 2:
            return jsonify({"success": False, "error": "Invalid name."}), 400
        updates["full_name"] = name
    if "phone" in data:
        phone = clean_str(data.get("phone"), 20)
        if not is_valid_phone(phone):
            return jsonify({"success": False, "error": "Invalid phone number."}), 400
        updates["phone"] = phone
    if "city" in data:
        updates["city"] = clean_str(data.get("city"), 80)
    if "status" in data:
        status = data.get("status")
        if status not in ("active", "suspended"):
            return jsonify({"success": False, "error": "Status must be active or suspended."}), 400
        updates["status"] = status

    res = db.passengers.update_one({"_id": oid}, {"$set": updates})
    if res.matched_count == 0:
        return jsonify({"success": False, "error": "Passenger not found."}), 404
    updated = db.passengers.find_one({"_id": oid}, {"password_hash": 0})
    return jsonify({"success": True, "passenger": serialize_doc(updated)})


# ---------------- BUS OPERATORS & BUSES ----------------
@admin_bp.get("/operators")
@admin_required
def admin_list_operators():
    db = get_db()
    ops = list(db.bus_operators.find({}).sort("name", 1))
    return jsonify({"success": True, "operators": serialize_doc(ops)})


@admin_bp.post("/operators")
@admin_required
@csrf_protect
def admin_create_operator():
    db = get_db()
    data = request.get_json(silent=True) or {}
    name = clean_str(data.get("name"), 120)
    phone = clean_str(data.get("contact_phone"), 25)
    try:
        rating = float(data.get("rating", 4.5))
        fleet_size = int(data.get("fleet_size", 10))
    except (ValueError, TypeError):
        return jsonify({"success": False, "error": "Invalid rating or fleet size."}), 400
    if len(name) < 2:
        return jsonify({"success": False, "error": "Operator name is required."}), 400

    doc = {
        "name": name,
        "contact_phone": phone,
        "rating": round(max(1.0, min(5.0, rating)), 1),
        "fleet_size": max(1, fleet_size),
        "is_demo_inventory": True,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    try:
        res = db.bus_operators.insert_one(doc)
    except DuplicateKeyError:
        return jsonify({"success": False, "error": "Bus operator already exists."}), 409
    doc["_id"] = res.inserted_id
    return jsonify({"success": True, "operator": serialize_doc(doc)}), 201


@admin_bp.get("/buses")
@admin_required
def admin_list_buses():
    db = get_db()
    items = list(db.buses.find({}).sort("journey_date", 1).limit(100))
    return jsonify({"success": True, "buses": serialize_doc(items)})


@admin_bp.post("/buses")
@admin_required
@csrf_protect
def admin_create_bus():
    db = get_db()
    data = request.get_json(silent=True) or {}
    operator_name = clean_str(data.get("operator_name"), 120)
    from_city = clean_str(data.get("from_city"), 80)
    to_city = clean_str(data.get("to_city"), 80)
    journey_date = clean_str(data.get("journey_date"), 20)
    departure_time = clean_str(data.get("departure_time"), 10)
    arrival_time = clean_str(data.get("arrival_time"), 10)
    duration = clean_str(data.get("duration"), 30) or "6h 00m"
    seat_style = clean_str(data.get("seat_style"), 20) or "Seater"
    is_ac = bool(data.get("is_ac", True))
    bus_type = clean_str(data.get("bus_type"), 40) or f"{'AC' if is_ac else 'Non-AC'} {seat_style}"

    try:
        price = float(data.get("price"))
        rating = float(data.get("rating", 4.4))
    except (ValueError, TypeError):
        return jsonify({"success": False, "error": "Valid ticket price is required."}), 400

    if not all([operator_name, from_city, to_city, journey_date, departure_time, arrival_time]):
        return jsonify({"success": False, "error": "All bus route & schedule fields are required."}), 400

    layout = _seat_layout_24_sleeper() if seat_style.lower() == "sleeper" else _seat_layout_32()
    op = db.bus_operators.find_one({"name": operator_name})
    doc = {
        "operator_id": str(op["_id"]) if op else "",
        "operator_name": operator_name,
        "from_city": from_city,
        "to_city": to_city,
        "journey_date": journey_date,
        "bus_type": bus_type,
        "is_ac": is_ac,
        "seat_style": seat_style,
        "departure_time": departure_time,
        "arrival_time": arrival_time,
        "duration": duration,
        "price": round(price, 2),
        "rating": round(max(1.0, min(5.0, rating)), 1),
        "total_seats": len(layout),
        "available_seats": len(layout),
        "booked_seats": [],
        "seat_layout": layout,
        "boarding_points": [p.strip() for p in (data.get("boarding_points") or [f"{from_city} Central"]) if str(p).strip()],
        "dropping_points": [p.strip() for p in (data.get("dropping_points") or [f"{to_city} Central"]) if str(p).strip()],
        "is_demo_inventory": True,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    res = db.buses.insert_one(doc)
    doc["_id"] = res.inserted_id
    return jsonify({"success": True, "bus": serialize_doc(doc)}), 201


@admin_bp.put("/buses/<bid>")
@admin_required
@csrf_protect
def admin_update_bus(bid: str):
    db = get_db()
    oid = to_object_id(bid)
    if not oid:
        return jsonify({"success": False, "error": "Invalid bus ID."}), 400
    data = request.get_json(silent=True) or {}
    updates = {}
    for field in ("from_city", "to_city", "journey_date", "departure_time", "arrival_time", "duration", "bus_type"):
        if field in data and str(data[field]).strip():
            updates[field] = clean_str(data[field], 80)
    if "price" in data:
        try:
            updates["price"] = round(float(data["price"]), 2)
        except (ValueError, TypeError):
            return jsonify({"success": False, "error": "Invalid price."}), 400
    if "available_seats" in data:
        try:
            updates["available_seats"] = max(0, int(data["available_seats"]))
        except (ValueError, TypeError):
            return jsonify({"success": False, "error": "Invalid available seats count."}), 400

    res = db.buses.update_one({"_id": oid}, {"$set": updates})
    if res.matched_count == 0:
        return jsonify({"success": False, "error": "Bus not found."}), 404
    return jsonify({"success": True, "bus": serialize_doc(db.buses.find_one({"_id": oid}))})


@admin_bp.delete("/buses/<bid>")
@admin_required
@csrf_protect
def admin_delete_bus(bid: str):
    db = get_db()
    oid = to_object_id(bid)
    if not oid:
        return jsonify({"success": False, "error": "Invalid bus ID."}), 400
    res = db.buses.delete_one({"_id": oid})
    if res.deleted_count == 0:
        return jsonify({"success": False, "error": "Bus not found."}), 404
    return jsonify({"success": True, "message": "Bus deleted."})


# ---------------- TRAIN MANAGEMENT ----------------
@admin_bp.get("/trains")
@admin_required
def admin_list_trains():
    db = get_db()
    items = list(db.trains.find({}).sort("train_number", 1))
    return jsonify({"success": True, "trains": serialize_doc(items)})


@admin_bp.post("/trains")
@admin_required
@csrf_protect
def admin_create_train():
    db = get_db()
    data = request.get_json(silent=True) or {}
    train_number = clean_str(data.get("train_number"), 20).upper()
    train_name = clean_str(data.get("train_name"), 120)
    source = clean_str(data.get("source_station"), 80)
    dest = clean_str(data.get("destination_station"), 80)
    dep = clean_str(data.get("departure_time"), 10)
    arr = clean_str(data.get("arrival_time"), 10)
    duration = clean_str(data.get("duration"), 30) or "8h 00m"
    try:
        sl_fare = float(data.get("sl_fare", 450))
        ac3_fare = float(data.get("ac3_fare", 1150))
        seats = int(data.get("seats_per_class", 40))
    except (ValueError, TypeError):
        return jsonify({"success": False, "error": "Invalid train fare or seats."}), 400

    if not all([train_number, train_name, source, dest, dep, arr]):
        return jsonify({"success": False, "error": "All train fields are required."}), 400

    doc = {
        "train_number": train_number,
        "train_name": train_name,
        "source_station": source,
        "destination_station": dest,
        "departure_time": dep,
        "arrival_time": arr,
        "duration": duration,
        "runs_daily": bool(data.get("runs_daily", True)),
        "journey_date": clean_str(data.get("journey_date"), 20) or datetime.now().strftime("%Y-%m-%d"),
        "classes": {
            "SL": {"label": "Sleeper (SL)", "fare": sl_fare, "available_seats": seats, "coach_prefix": "S1"},
            "3A": {"label": "AC 3 Tier (3A)", "fare": ac3_fare, "available_seats": seats, "coach_prefix": "B1"},
        },
        "is_demo_inventory": True,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    try:
        res = db.trains.insert_one(doc)
    except DuplicateKeyError:
        return jsonify({"success": False, "error": "Train number already exists."}), 409
    doc["_id"] = res.inserted_id
    return jsonify({"success": True, "train": serialize_doc(doc)}), 201


@admin_bp.put("/trains/<tid>")
@admin_required
@csrf_protect
def admin_update_train(tid: str):
    db = get_db()
    oid = to_object_id(tid)
    if not oid:
        return jsonify({"success": False, "error": "Invalid train ID."}), 400
    data = request.get_json(silent=True) or {}
    updates = {}
    for field in ("train_name", "source_station", "destination_station", "departure_time", "arrival_time", "duration"):
        if field in data and str(data[field]).strip():
            updates[field] = clean_str(data[field], 120)
    if "class_code" in data and data["class_code"]:
        cc = clean_str(data["class_code"], 10)
        if "fare" in data:
            updates[f"classes.{cc}.fare"] = float(data["fare"])
        if "available_seats" in data:
            updates[f"classes.{cc}.available_seats"] = int(data["available_seats"])

    res = db.trains.update_one({"_id": oid}, {"$set": updates})
    if res.matched_count == 0:
        return jsonify({"success": False, "error": "Train not found."}), 404
    return jsonify({"success": True, "train": serialize_doc(db.trains.find_one({"_id": oid}))})


@admin_bp.delete("/trains/<tid>")
@admin_required
@csrf_protect
def admin_delete_train(tid: str):
    db = get_db()
    oid = to_object_id(tid)
    if not oid:
        return jsonify({"success": False, "error": "Invalid train ID."}), 400
    res = db.trains.delete_one({"_id": oid})
    if res.deleted_count == 0:
        return jsonify({"success": False, "error": "Train not found."}), 404
    return jsonify({"success": True, "message": "Train deleted."})


# ---------------- FLIGHT MANAGEMENT ----------------
@admin_bp.get("/flights")
@admin_required
def admin_list_flights():
    db = get_db()
    items = list(db.flights.find({}).sort("flight_number", 1))
    return jsonify({"success": True, "flights": serialize_doc(items)})


@admin_bp.post("/flights")
@admin_required
@csrf_protect
def admin_create_flight():
    db = get_db()
    data = request.get_json(silent=True) or {}
    airline = clean_str(data.get("airline"), 120)
    flight_number = clean_str(data.get("flight_number"), 20).upper()
    dep_city = clean_str(data.get("departure_city"), 80)
    arr_city = clean_str(data.get("arrival_city"), 80)
    dep_time = clean_str(data.get("departure_time"), 10)
    arr_time = clean_str(data.get("arrival_time"), 10)
    duration = clean_str(data.get("duration"), 30) or "2h 00m"
    baggage = clean_str(data.get("baggage"), 80) or "15 kg Check-in + 7 kg Cabin"

    try:
        eco_fare = float(data.get("economy_fare", 3900))
        bus_fare = float(data.get("business_fare", 9900))
        seats = int(data.get("seats", 40))
    except (ValueError, TypeError):
        return jsonify({"success": False, "error": "Invalid flight fare or seats."}), 400

    if not all([airline, flight_number, dep_city, arr_city, dep_time, arr_time]):
        return jsonify({"success": False, "error": "All flight fields are required."}), 400

    doc = {
        "airline": airline,
        "flight_number": flight_number,
        "departure_city": dep_city,
        "arrival_city": arr_city,
        "departure_date": clean_str(data.get("departure_date"), 20) or datetime.now().strftime("%Y-%m-%d"),
        "runs_daily": bool(data.get("runs_daily", True)),
        "departure_time": dep_time,
        "arrival_time": arr_time,
        "duration": duration,
        "stops": clean_str(data.get("stops"), 30) or "Non-stop",
        "baggage": baggage,
        "classes": {
            "Economy": {"fare": eco_fare, "available_seats": seats},
            "Business": {"fare": bus_fare, "available_seats": max(4, seats // 4)},
        },
        "is_demo_inventory": True,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    try:
        res = db.flights.insert_one(doc)
    except DuplicateKeyError:
        return jsonify({"success": False, "error": "Flight number already exists."}), 409
    doc["_id"] = res.inserted_id
    return jsonify({"success": True, "flight": serialize_doc(doc)}), 201


@admin_bp.put("/flights/<fid>")
@admin_required
@csrf_protect
def admin_update_flight(fid: str):
    db = get_db()
    oid = to_object_id(fid)
    if not oid:
        return jsonify({"success": False, "error": "Invalid flight ID."}), 400
    data = request.get_json(silent=True) or {}
    updates = {}
    for field in ("airline", "departure_city", "arrival_city", "departure_time", "arrival_time", "duration", "baggage"):
        if field in data and str(data[field]).strip():
            updates[field] = clean_str(data[field], 120)
    if "travel_class" in data and data["travel_class"]:
        tc = clean_str(data["travel_class"], 40)
        if "fare" in data:
            updates[f"classes.{tc}.fare"] = float(data["fare"])
        if "available_seats" in data:
            updates[f"classes.{tc}.available_seats"] = int(data["available_seats"])

    res = db.flights.update_one({"_id": oid}, {"$set": updates})
    if res.matched_count == 0:
        return jsonify({"success": False, "error": "Flight not found."}), 404
    return jsonify({"success": True, "flight": serialize_doc(db.flights.find_one({"_id": oid}))})


@admin_bp.delete("/flights/<fid>")
@admin_required
@csrf_protect
def admin_delete_flight(fid: str):
    db = get_db()
    oid = to_object_id(fid)
    if not oid:
        return jsonify({"success": False, "error": "Invalid flight ID."}), 400
    res = db.flights.delete_one({"_id": oid})
    if res.deleted_count == 0:
        return jsonify({"success": False, "error": "Flight not found."}), 404
    return jsonify({"success": True, "message": "Flight deleted."})


# ---------------- HOTEL MANAGEMENT ----------------
@admin_bp.get("/hotels")
@admin_required
def admin_list_hotels():
    db = get_db()
    items = list(db.hotels.find({}).sort("destination", 1))
    return jsonify({"success": True, "hotels": serialize_doc(items)})


@admin_bp.post("/hotels")
@admin_required
@csrf_protect
def admin_create_hotel():
    db = get_db()
    data = request.get_json(silent=True) or {}
    name = clean_str(data.get("name"), 140)
    destination = clean_str(data.get("destination"), 80)
    location = clean_str(data.get("location"), 140)
    try:
        rating = float(data.get("rating", 4.5))
        price = float(data.get("price_per_night", 4000))
        rooms = int(data.get("available_rooms", 10))
    except (ValueError, TypeError):
        return jsonify({"success": False, "error": "Invalid hotel pricing or room count."}), 400

    if not all([name, destination, location]):
        return jsonify({"success": False, "error": "Hotel name, destination, and location are required."}), 400

    facilities = data.get("facilities") or ["Free Wi-Fi", "Breakfast Included", "24/7 Concierge"]
    if isinstance(facilities, str):
        facilities = [f.strip() for f in facilities.split(",") if f.strip()]

    doc = {
        "name": name,
        "destination": destination,
        "location": location,
        "rating": round(max(1.0, min(5.0, rating)), 1),
        "image_url": clean_str(data.get("image_url"), 250) or "/images/hotel-bengaluru.svg",
        "facilities": facilities,
        "room_types": [
            {
                "type": clean_str(data.get("room_type"), 60) or "Deluxe Room",
                "price_per_night": round(price, 2),
                "available_rooms": max(1, rooms),
                "max_guests": 2,
            }
        ],
        "is_demo_inventory": True,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    res = db.hotels.insert_one(doc)
    doc["_id"] = res.inserted_id
    return jsonify({"success": True, "hotel": serialize_doc(doc)}), 201


@admin_bp.put("/hotels/<hid>")
@admin_required
@csrf_protect
def admin_update_hotel(hid: str):
    db = get_db()
    oid = to_object_id(hid)
    if not oid:
        return jsonify({"success": False, "error": "Invalid hotel ID."}), 400
    data = request.get_json(silent=True) or {}
    updates = {}
    for field in ("name", "destination", "location"):
        if field in data and str(data[field]).strip():
            updates[field] = clean_str(data[field], 140)
    if "rating" in data:
        updates["rating"] = round(float(data["rating"]), 1)

    if updates:
        res = db.hotels.update_one({"_id": oid}, {"$set": updates})
        if res.matched_count == 0:
            return jsonify({"success": False, "error": "Hotel not found."}), 404

    if "room_type" in data and data["room_type"]:
        rt = clean_str(data["room_type"], 60)
        room_set = {}
        if "price_per_night" in data:
            room_set["room_types.$.price_per_night"] = round(float(data["price_per_night"]), 2)
        if "available_rooms" in data:
            room_set["room_types.$.available_rooms"] = max(0, int(data["available_rooms"]))
        if room_set:
            db.hotels.update_one({"_id": oid, "room_types.type": rt}, {"$set": room_set})

    return jsonify({"success": True, "hotel": serialize_doc(db.hotels.find_one({"_id": oid}))})


@admin_bp.delete("/hotels/<hid>")
@admin_required
@csrf_protect
def admin_delete_hotel(hid: str):
    db = get_db()
    oid = to_object_id(hid)
    if not oid:
        return jsonify({"success": False, "error": "Invalid hotel ID."}), 400
    res = db.hotels.delete_one({"_id": oid})
    if res.deleted_count == 0:
        return jsonify({"success": False, "error": "Hotel not found."}), 404
    return jsonify({"success": True, "message": "Hotel deleted."})


# ---------------- BOOKING MANAGEMENT ----------------
@admin_bp.get("/bookings")
@admin_required
def admin_list_bookings():
    db = get_db()
    booking_id = (request.args.get("booking_id") or "").strip()
    service_type = (request.args.get("service_type") or "").strip().lower()
    status = (request.args.get("status") or "").strip()

    query: dict = {}
    if booking_id:
        query["booking_id"] = {"$regex": re.escape(booking_id), "$options": "i"}
    if service_type in ("bus", "train", "flight", "hotel"):
        query["service_type"] = service_type
    if status:
        query["booking_status"] = status

    items = list(db.bookings.find(query).sort("created_at", -1).limit(100))
    return jsonify({"success": True, "bookings": serialize_doc(items)})


@admin_bp.post("/bookings/<booking_id>/cancel")
@admin_required
@csrf_protect
def admin_cancel_booking(booking_id: str):
    db = get_db()
    booking = db.bookings.find_one({"booking_id": booking_id})
    if not booking:
        return jsonify({"success": False, "error": "Booking not found."}), 404
    if booking.get("booking_status") == "Cancelled":
        return jsonify({"success": False, "error": "Booking is already cancelled."}), 400

    release_inventory_for_booking(db, booking)
    now_iso = datetime.now(timezone.utc).isoformat()
    db.bookings.update_one(
        {"booking_id": booking_id},
        {
            "$set": {
                "booking_status": "Cancelled",
                "payment_status": "Refunded by Admin (Demo)"
                if "Paid" in (booking.get("payment_status") or "")
                or "Verified" in (booking.get("payment_status") or "")
                else "Cancelled",
                "updated_at": now_iso,
            }
        },
    )
    return jsonify(
        {
            "success": True,
            "message": "Booking cancelled by administrator.",
            "booking": serialize_doc(db.bookings.find_one({"booking_id": booking_id})),
        }
    )

"""Centralized booking creation, atomic seat/room allocation, and cancellation."""

import secrets
from datetime import datetime, timezone
from pymongo import ReturnDocument
from backend.database import to_object_id


def generate_booking_id(service_type: str) -> str:
    """Generate a unique readable booking ID like VH-BUS-20261202-A9F3C1."""
    prefix_map = {"bus": "BUS", "train": "TRN", "flight": "FLT", "hotel": "HTL"}
    code = prefix_map.get(service_type, "TRV")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    rand = secrets.token_hex(3).upper()
    return f"VH-{code}-{stamp}-{rand}"


def calculate_nights(check_in: str, check_out: str) -> int:
    """Compute positive integer nights between YYYY-MM-DD dates."""
    d1 = datetime.strptime(check_in, "%Y-%m-%d")
    d2 = datetime.strptime(check_out, "%Y-%m-%d")
    nights = (d2 - d1).days
    return nights if nights > 0 else 0


def allocate_inventory_and_create_booking(db, passenger_doc, payload: dict):
    """
    Atomically reserve seats/rooms and create a pending booking record.

    Returns (booking_doc, error_message, status_code).
    """
    service_type = payload.get("service_type", "").lower()
    service_id = payload.get("service_id", "")
    passengers_info = payload.get("passengers") or []

    if service_type not in ("bus", "train", "flight", "hotel"):
        return None, "Invalid service type.", 400

    oid = to_object_id(service_id)
    if not oid:
        return None, "Invalid service identifier.", 400

    if not isinstance(passengers_info, list) or len(passengers_info) == 0:
        return None, "At least one passenger/guest detail is required.", 400

    for p in passengers_info:
        if not (p.get("name") or "").strip():
            return None, "Every passenger/guest must have a full name.", 400

    now_iso = datetime.now(timezone.utc).isoformat()
    booking_id = generate_booking_id(service_type)
    selected_items = []
    unit_price = 0.0
    total_amount = 0.0
    provider_name = ""
    journey_summary = {}

    if service_type == "bus":
        seats = payload.get("selected_seats") or []
        if not seats or not isinstance(seats, list):
            return None, "Please select at least one bus seat.", 400
        seats = [str(s).strip().upper() for s in seats if str(s).strip()]
        if len(seats) != len(set(seats)):
            return None, "Duplicate seat selection is not allowed.", 400
        if len(seats) != len(passengers_info):
            return None, "Number of passenger details must match selected seats.", 400

        # Atomic check & update: none of `seats` in `booked_seats`, and enough available_seats
        updated = db.buses.find_one_and_update(
            {
                "_id": oid,
                "booked_seats": {"$nin": seats},
                "available_seats": {"$gte": len(seats)},
            },
            {
                "$push": {"booked_seats": {"$each": seats}},
                "$inc": {"available_seats": -len(seats)},
            },
            return_document=ReturnDocument.AFTER,
        )
        if not updated:
            return (
                None,
                "Selected bus seats are no longer available or already booked.",
                409,
            )

        # Ensure all requested seats actually exist in bus layout
        valid_layout = set(updated.get("seat_layout", []))
        if valid_layout and not set(seats).issubset(valid_layout):
            # Rollback
            db.buses.update_one(
                {"_id": oid},
                {
                    "$pull": {"booked_seats": {"$in": seats}},
                    "$inc": {"available_seats": len(seats)},
                },
            )
            return None, "One or more selected seats do not exist on this bus.", 400

        unit_price = float(updated["price"])
        total_amount = round(unit_price * len(seats), 2)
        selected_items = seats
        provider_name = updated.get("operator_name", "Bus Operator")
        journey_summary = {
            "from": updated.get("from_city"),
            "to": updated.get("to_city"),
            "date": payload.get("journey_date") or updated.get("journey_date"),
            "departure_time": updated.get("departure_time"),
            "arrival_time": updated.get("arrival_time"),
            "duration": updated.get("duration"),
            "bus_type": updated.get("bus_type"),
            "boarding_point": payload.get("boarding_point") or (updated.get("boarding_points") or [""])[0],
            "dropping_point": payload.get("dropping_point") or (updated.get("dropping_points") or [""])[0],
            "is_demo_inventory": bool(updated.get("is_demo_inventory", True)),
        }

    elif service_type == "train":
        travel_class = (payload.get("travel_class") or "").strip()
        num_passengers = len(passengers_info)
        if not travel_class:
            return None, "Please select a travel class.", 400

        train = db.trains.find_one({"_id": oid})
        if not train:
            return None, "Train not found.", 404
        classes = train.get("classes") or {}
        if travel_class not in classes:
            return None, f"Invalid travel class '{travel_class}' for this train.", 400

        seat_field = f"classes.{travel_class}.available_seats"
        updated = db.trains.find_one_and_update(
            {"_id": oid, seat_field: {"$gte": num_passengers}},
            {"$inc": {seat_field: -num_passengers}},
            return_document=ReturnDocument.AFTER,
        )
        if not updated:
            return None, f"Not enough seats available in {travel_class} class.", 409

        class_info = updated["classes"][travel_class]
        unit_price = float(class_info["fare"])
        total_amount = round(unit_price * num_passengers, 2)
        # Assign sequential demonstration coach/berth tags
        remaining_after = int(class_info["available_seats"])
        start_num = max(1, 72 - remaining_after - num_passengers + 1)
        coach = class_info.get("coach_prefix", "B1")
        selected_items = [f"{coach}-{start_num + i}" for i in range(num_passengers)]
        provider_name = f"{updated.get('train_name')} ({updated.get('train_number')})"
        journey_summary = {
            "from": updated.get("source_station"),
            "to": updated.get("destination_station"),
            "date": payload.get("journey_date") or updated.get("journey_date"),
            "departure_time": updated.get("departure_time"),
            "arrival_time": updated.get("arrival_time"),
            "duration": updated.get("duration"),
            "travel_class": travel_class,
            "train_number": updated.get("train_number"),
            "is_demo_inventory": bool(updated.get("is_demo_inventory", True)),
        }

    elif service_type == "flight":
        travel_class = (payload.get("travel_class") or "Economy").strip()
        num_passengers = len(passengers_info)
        flight = db.flights.find_one({"_id": oid})
        if not flight:
            return None, "Flight not found.", 404
        classes = flight.get("classes") or {}
        if travel_class not in classes:
            return None, f"Invalid cabin class '{travel_class}' for this flight.", 400

        seat_field = f"classes.{travel_class}.available_seats"
        updated = db.flights.find_one_and_update(
            {"_id": oid, seat_field: {"$gte": num_passengers}},
            {"$inc": {seat_field: -num_passengers}},
            return_document=ReturnDocument.AFTER,
        )
        if not updated:
            return None, f"Not enough seats available in {travel_class}.", 409

        class_info = updated["classes"][travel_class]
        unit_price = float(class_info["fare"])
        is_round_trip = bool(payload.get("return_date"))
        multiplier = 2 if is_round_trip else 1
        total_amount = round(unit_price * num_passengers * multiplier, 2)

        row_base = max(1, 30 - int(class_info["available_seats"]))
        seat_letters = ["A", "B", "C", "D", "E", "F"]
        selected_items = [
            f"{row_base + (i // 6)}{seat_letters[i % 6]}" for i in range(num_passengers)
        ]
        provider_name = f"{updated.get('airline')} ({updated.get('flight_number')})"
        journey_summary = {
            "from": updated.get("departure_city"),
            "to": updated.get("arrival_city"),
            "date": payload.get("departure_date") or updated.get("departure_date"),
            "return_date": payload.get("return_date") or "",
            "departure_time": updated.get("departure_time"),
            "arrival_time": updated.get("arrival_time"),
            "duration": updated.get("duration"),
            "travel_class": travel_class,
            "flight_number": updated.get("flight_number"),
            "baggage": updated.get("baggage"),
            "trip_type": "Round Trip" if is_round_trip else "One Way",
            "is_demo_inventory": bool(updated.get("is_demo_inventory", True)),
        }

    elif service_type == "hotel":
        room_type = (payload.get("room_type") or "").strip()
        check_in = (payload.get("check_in") or "").strip()
        check_out = (payload.get("check_out") or "").strip()
        try:
            rooms_count = int(payload.get("rooms_count") or 1)
            guests_count = int(payload.get("guests_count") or len(passengers_info))
        except (ValueError, TypeError):
            return None, "Invalid rooms or guests count.", 400

        if not room_type or not check_in or not check_out or rooms_count < 1:
            return None, "Hotel room type, check-in/out dates, and room count are required.", 400

        try:
            nights = calculate_nights(check_in, check_out)
        except ValueError:
            return None, "Invalid check-in or check-out date format (YYYY-MM-DD).", 400
        if nights <= 0:
            return None, "Check-out date must be after check-in date.", 400

        updated = db.hotels.find_one_and_update(
            {
                "_id": oid,
                "room_types": {
                    "$elemMatch": {
                        "type": room_type,
                        "available_rooms": {"$gte": rooms_count},
                    }
                },
            },
            {"$inc": {"room_types.$.available_rooms": -rooms_count}},
            return_document=ReturnDocument.AFTER,
        )
        if not updated:
            return None, f"Not enough '{room_type}' rooms available at this hotel.", 409

        matched_room = next(
            (r for r in updated.get("room_types", []) if r.get("type") == room_type),
            None,
        )
        unit_price = float(matched_room["price_per_night"])
        total_amount = round(unit_price * rooms_count * nights, 2)
        selected_items = [f"{room_type} x {rooms_count} room(s) for {nights} night(s)"]
        provider_name = updated.get("name", "Hotel")
        journey_summary = {
            "destination": updated.get("destination"),
            "location": updated.get("location"),
            "check_in": check_in,
            "check_out": check_out,
            "nights": nights,
            "rooms_count": rooms_count,
            "guests_count": guests_count,
            "room_type": room_type,
            "date": check_in,
            "is_demo_inventory": bool(updated.get("is_demo_inventory", True)),
        }

    booking_doc = {
        "booking_id": booking_id,
        "passenger_id": str(passenger_doc["_id"]),
        "passenger_name": passenger_doc.get("full_name"),
        "passenger_email": passenger_doc.get("email"),
        "service_type": service_type,
        "service_id": str(oid),
        "provider_name": provider_name,
        "selected_items": selected_items,
        "travel_class": journey_summary.get("travel_class") or journey_summary.get("room_type") or "",
        "rooms_count": journey_summary.get("rooms_count", 0),
        "passengers": passengers_info,
        "journey_details": journey_summary,
        "unit_price": unit_price,
        "total_amount": total_amount,
        "currency": "INR",
        "booking_status": "Pending Payment",
        "payment_status": "Pending",
        "payment_id": None,
        "payment_method": None,
        "gateway_mode": None,
        "created_at": now_iso,
        "updated_at": now_iso,
    }

    res = db.bookings.insert_one(booking_doc)
    booking_doc["_id"] = res.inserted_id
    return booking_doc, None, 201


def release_inventory_for_booking(db, booking_doc):
    """Release reserved seats/rooms back to MongoDB when cancelled or payment fails."""
    service_type = booking_doc.get("service_type")
    oid = to_object_id(booking_doc.get("service_id", ""))
    if not oid:
        return

    if service_type == "bus":
        seats = booking_doc.get("selected_items") or []
        if seats:
            db.buses.update_one(
                {"_id": oid},
                {
                    "$pull": {"booked_seats": {"$in": seats}},
                    "$inc": {"available_seats": len(seats)},
                },
            )
    elif service_type == "train":
        tclass = booking_doc.get("travel_class")
        qty = len(booking_doc.get("passengers") or [])
        if tclass and qty > 0:
            db.trains.update_one(
                {"_id": oid},
                {"$inc": {f"classes.{tclass}.available_seats": qty}},
            )
    elif service_type == "flight":
        tclass = booking_doc.get("travel_class")
        qty = len(booking_doc.get("passengers") or [])
        if tclass and qty > 0:
            db.flights.update_one(
                {"_id": oid},
                {"$inc": {f"classes.{tclass}.available_seats": qty}},
            )
    elif service_type == "hotel":
        room_type = booking_doc.get("travel_class")
        rooms_count = int(booking_doc.get("rooms_count") or 1)
        if room_type and rooms_count > 0:
            db.hotels.update_one(
                {"_id": oid, "room_types.type": room_type},
                {"$inc": {"room_types.$.available_rooms": rooms_count}},
            )

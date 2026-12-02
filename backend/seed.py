"""Database initialization and realistic sample demonstration data seeder."""

from datetime import datetime, timedelta, timezone
from werkzeug.security import generate_password_hash
from backend.config import Config
from backend.database import ensure_indexes


def _seat_layout_32() -> list[str]:
    """Generate a 32-seat 2+2 coach layout (1A..8D)."""
    seats = []
    for row in range(1, 9):
        for col in ("A", "B", "C", "D"):
            seats.append(f"{row}{col}")
    return seats


def _seat_layout_24_sleeper() -> list[str]:
    """Generate a 24-berth sleeper layout (L1..L12, U1..U12)."""
    return [f"L{i}" for i in range(1, 13)] + [f"U{i}" for i in range(1, 13)]


def seed_database(db, force: bool = False):
    """Populate MongoDB collections with demonstration inventory if empty."""
    ensure_indexes(db)
    now_iso = datetime.now(timezone.utc).isoformat()
    today = datetime.now().date()
    dates = [(today + timedelta(days=offset)).strftime("%Y-%m-%d") for offset in range(0, 7)]

    # 1. Seed default administrator
    if force or db.administrators.count_documents({}) == 0:
        db.administrators.update_one(
            {"email": Config.DEFAULT_ADMIN_EMAIL.lower()},
            {
                "$setOnInsert": {
                    "full_name": "System Administrator",
                    "email": Config.DEFAULT_ADMIN_EMAIL.lower(),
                    "password_hash": generate_password_hash(Config.DEFAULT_ADMIN_PASSWORD),
                    "role": "admin",
                    "created_at": now_iso,
                }
            },
            upsert=True,
        )

    # 2. Seed demo passenger account for quick testing
    if force or db.passengers.count_documents({}) == 0:
        db.passengers.update_one(
            {"email": "demo.passenger@voyagehub.local"},
            {
                "$setOnInsert": {
                    "full_name": "Aarav Sharma",
                    "email": "demo.passenger@voyagehub.local",
                    "phone": "+91 9876543210",
                    "city": "Bengaluru",
                    "password_hash": generate_password_hash("Passenger@123"),
                    "status": "active",
                    "role": "passenger",
                    "created_at": now_iso,
                    "updated_at": now_iso,
                }
            },
            upsert=True,
        )

    # 3. Seed bus operators
    if force or db.bus_operators.count_documents({}) == 0:
        operators_data = [
            {
                "name": "Orange Travels (Demo)",
                "rating": 4.6,
                "contact_phone": "+91 8001122334",
                "fleet_size": 45,
                "is_demo_inventory": True,
                "created_at": now_iso,
            },
            {
                "name": "VRL Express Lines (Demo)",
                "rating": 4.4,
                "contact_phone": "+91 8002233445",
                "fleet_size": 60,
                "is_demo_inventory": True,
                "created_at": now_iso,
            },
            {
                "name": "Kaveri Prime Coaches (Demo)",
                "rating": 4.8,
                "contact_phone": "+91 8003344556",
                "fleet_size": 30,
                "is_demo_inventory": True,
                "created_at": now_iso,
            },
            {
                "name": "ZingBlue Intercity (Demo)",
                "rating": 4.2,
                "contact_phone": "+91 8004455667",
                "fleet_size": 52,
                "is_demo_inventory": True,
                "created_at": now_iso,
            },
        ]
        for op in operators_data:
            db.bus_operators.update_one({"name": op["name"]}, {"$setOnInsert": op}, upsert=True)

    operators = list(db.bus_operators.find({}))
    op_map = {o["name"]: str(o["_id"]) for o in operators}

    # 4. Seed buses across popular routes & next 7 days
    if force or db.buses.count_documents({}) == 0:
        base_bus_routes = [
            {
                "operator_name": "Orange Travels (Demo)",
                "from_city": "Hyderabad",
                "to_city": "Bengaluru",
                "bus_type": "AC Sleeper",
                "is_ac": True,
                "seat_style": "Sleeper",
                "departure_time": "21:30",
                "arrival_time": "06:45",
                "duration": "9h 15m",
                "price": 1299.0,
                "rating": 4.6,
                "boarding_points": ["Kukatpally", "Ameerpet", "Gachibowli"],
                "dropping_points": ["Hebbal", "Majestic", "Electronic City"],
                "booked_seats": ["L1", "L2", "U5"],
                "layout": _seat_layout_24_sleeper(),
            },
            {
                "operator_name": "Kaveri Prime Coaches (Demo)",
                "from_city": "Hyderabad",
                "to_city": "Bengaluru",
                "bus_type": "AC Seater",
                "is_ac": True,
                "seat_style": "Seater",
                "departure_time": "22:15",
                "arrival_time": "07:00",
                "duration": "8h 45m",
                "price": 999.0,
                "rating": 4.8,
                "boarding_points": ["Miyapur", "Madhapur", "Shamshabad"],
                "dropping_points": ["Silk Board", "Madiwala"],
                "booked_seats": ["1A", "1B", "3C", "4D"],
                "layout": _seat_layout_32(),
            },
            {
                "operator_name": "ZingBlue Intercity (Demo)",
                "from_city": "Hyderabad",
                "to_city": "Bengaluru",
                "bus_type": "Non-AC Sleeper",
                "is_ac": False,
                "seat_style": "Sleeper",
                "departure_time": "20:00",
                "arrival_time": "05:45",
                "duration": "9h 45m",
                "price": 790.0,
                "rating": 4.1,
                "boarding_points": ["LB Nagar", "Dilsukhnagar"],
                "dropping_points": ["Majestic", "Kalasipalyam"],
                "booked_seats": ["L4", "U8"],
                "layout": _seat_layout_24_sleeper(),
            },
            {
                "operator_name": "VRL Express Lines (Demo)",
                "from_city": "Mumbai",
                "to_city": "Pune",
                "bus_type": "AC Seater",
                "is_ac": True,
                "seat_style": "Seater",
                "departure_time": "07:30",
                "arrival_time": "11:00",
                "duration": "3h 30m",
                "price": 549.0,
                "rating": 4.5,
                "boarding_points": ["Dadar East", "Sion", "Vashi"],
                "dropping_points": ["Wakad", "Shivaji Nagar", "Swargate"],
                "booked_seats": ["2A", "2B"],
                "layout": _seat_layout_32(),
            },
            {
                "operator_name": "ZingBlue Intercity (Demo)",
                "from_city": "Mumbai",
                "to_city": "Pune",
                "bus_type": "Non-AC Seater",
                "is_ac": False,
                "seat_style": "Seater",
                "departure_time": "16:30",
                "arrival_time": "20:15",
                "duration": "3h 45m",
                "price": 380.0,
                "rating": 4.0,
                "boarding_points": ["Borivali", "Thane"],
                "dropping_points": ["Hinjewadi", "Pune Station"],
                "booked_seats": ["5C", "5D"],
                "layout": _seat_layout_32(),
            },
            {
                "operator_name": "Kaveri Prime Coaches (Demo)",
                "from_city": "Chennai",
                "to_city": "Bengaluru",
                "bus_type": "AC Sleeper",
                "is_ac": True,
                "seat_style": "Sleeper",
                "departure_time": "22:30",
                "arrival_time": "05:30",
                "duration": "7h 00m",
                "price": 1150.0,
                "rating": 4.7,
                "boarding_points": ["Koyambedu", "Guindy", "Sriperumbudur"],
                "dropping_points": ["Electronic City", "Silk Board", "Majestic"],
                "booked_seats": ["L3", "U2"],
                "layout": _seat_layout_24_sleeper(),
            },
            {
                "operator_name": "Orange Travels (Demo)",
                "from_city": "Delhi",
                "to_city": "Jaipur",
                "bus_type": "AC Seater",
                "is_ac": True,
                "seat_style": "Seater",
                "departure_time": "06:30",
                "arrival_time": "11:45",
                "duration": "5h 15m",
                "price": 699.0,
                "rating": 4.5,
                "boarding_points": ["Kashmere Gate", "Dhaula Kuan", "IFFCO Chowk"],
                "dropping_points": ["Sindhi Camp", "Narayan Singh Circle"],
                "booked_seats": ["1C", "1D", "6A"],
                "layout": _seat_layout_32(),
            },
        ]

        bus_docs = []
        for d in dates[:4]:
            for b in base_bus_routes:
                layout = b["layout"]
                booked = list(b["booked_seats"])
                bus_docs.append(
                    {
                        "operator_id": op_map.get(b["operator_name"], ""),
                        "operator_name": b["operator_name"],
                        "from_city": b["from_city"],
                        "to_city": b["to_city"],
                        "journey_date": d,
                        "bus_type": b["bus_type"],
                        "is_ac": b["is_ac"],
                        "seat_style": b["seat_style"],
                        "departure_time": b["departure_time"],
                        "arrival_time": b["arrival_time"],
                        "duration": b["duration"],
                        "price": b["price"],
                        "rating": b["rating"],
                        "total_seats": len(layout),
                        "available_seats": len(layout) - len(booked),
                        "booked_seats": booked,
                        "seat_layout": layout,
                        "boarding_points": b["boarding_points"],
                        "dropping_points": b["dropping_points"],
                        "is_demo_inventory": True,
                        "created_at": now_iso,
                    }
                )
        if bus_docs:
            db.buses.insert_many(bus_docs)

    # 5. Seed trains (demonstration schedules)
    if force or db.trains.count_documents({}) == 0:
        trains_data = [
            {
                "train_number": "12785-DEMO",
                "train_name": "Kacheguda - Bengaluru Superfast (Demo)",
                "source_station": "Hyderabad",
                "destination_station": "Bengaluru",
                "departure_time": "19:05",
                "arrival_time": "06:25",
                "duration": "11h 20m",
                "runs_daily": True,
                "journey_date": dates[0],
                "classes": {
                    "SL": {"label": "Sleeper (SL)", "fare": 420.0, "available_seats": 48, "coach_prefix": "S3"},
                    "3A": {"label": "AC 3 Tier (3A)", "fare": 1095.0, "available_seats": 32, "coach_prefix": "B2"},
                    "2A": {"label": "AC 2 Tier (2A)", "fare": 1580.0, "available_seats": 18, "coach_prefix": "A1"},
                    "1A": {"label": "First AC (1A)", "fare": 2650.0, "available_seats": 8, "coach_prefix": "H1"},
                },
                "is_demo_inventory": True,
                "created_at": now_iso,
            },
            {
                "train_number": "12951-DEMO",
                "train_name": "Western Rajdhani Express (Demo)",
                "source_station": "Mumbai",
                "destination_station": "Delhi",
                "departure_time": "17:00",
                "arrival_time": "08:32",
                "duration": "15h 32m",
                "runs_daily": True,
                "journey_date": dates[0],
                "classes": {
                    "3A": {"label": "AC 3 Tier (3A)", "fare": 2150.0, "available_seats": 40, "coach_prefix": "B4"},
                    "2A": {"label": "AC 2 Tier (2A)", "fare": 2980.0, "available_seats": 24, "coach_prefix": "A2"},
                    "1A": {"label": "First AC (1A)", "fare": 4950.0, "available_seats": 10, "coach_prefix": "H1"},
                },
                "is_demo_inventory": True,
                "created_at": now_iso,
            },
            {
                "train_number": "12007-DEMO",
                "train_name": "Shatabdi Corridor Express (Demo)",
                "source_station": "Chennai",
                "destination_station": "Bengaluru",
                "departure_time": "06:00",
                "arrival_time": "10:50",
                "duration": "4h 50m",
                "runs_daily": True,
                "journey_date": dates[0],
                "classes": {
                    "CC": {"label": "AC Chair Car (CC)", "fare": 890.0, "available_seats": 54, "coach_prefix": "C1"},
                    "EC": {"label": "Exec. Chair Car (EC)", "fare": 1680.0, "available_seats": 16, "coach_prefix": "E1"},
                },
                "is_demo_inventory": True,
                "created_at": now_iso,
            },
            {
                "train_number": "12123-DEMO",
                "train_name": "Deccan Queen Intercity (Demo)",
                "source_station": "Mumbai",
                "destination_station": "Pune",
                "departure_time": "17:10",
                "arrival_time": "20:25",
                "duration": "3h 15m",
                "runs_daily": True,
                "journey_date": dates[0],
                "classes": {
                    "2S": {"label": "Second Sitting (2S)", "fare": 160.0, "available_seats": 68, "coach_prefix": "D2"},
                    "CC": {"label": "AC Chair Car (CC)", "fare": 520.0, "available_seats": 36, "coach_prefix": "C3"},
                },
                "is_demo_inventory": True,
                "created_at": now_iso,
            },
            {
                "train_number": "12015-DEMO",
                "train_name": "Ajmer Pink City Express (Demo)",
                "source_station": "Delhi",
                "destination_station": "Jaipur",
                "departure_time": "06:10",
                "arrival_time": "10:40",
                "duration": "4h 30m",
                "runs_daily": True,
                "journey_date": dates[0],
                "classes": {
                    "CC": {"label": "AC Chair Car (CC)", "fare": 780.0, "available_seats": 45, "coach_prefix": "C2"},
                    "EC": {"label": "Exec. Chair Car (EC)", "fare": 1490.0, "available_seats": 14, "coach_prefix": "E1"},
                },
                "is_demo_inventory": True,
                "created_at": now_iso,
            },
        ]
        for tr in trains_data:
            db.trains.update_one({"train_number": tr["train_number"]}, {"$setOnInsert": tr}, upsert=True)

    # 6. Seed flights
    if force or db.flights.count_documents({}) == 0:
        flights_data = [
            {
                "airline": "SkyIndia Airways (Demo)",
                "flight_number": "SI-402",
                "departure_city": "Hyderabad",
                "arrival_city": "Bengaluru",
                "departure_date": dates[0],
                "runs_daily": True,
                "departure_time": "08:15",
                "arrival_time": "09:30",
                "duration": "1h 15m",
                "stops": "Non-stop",
                "baggage": "15 kg Check-in + 7 kg Cabin",
                "classes": {
                    "Economy": {"fare": 3450.0, "available_seats": 42},
                    "Premium Economy": {"fare": 5200.0, "available_seats": 16},
                    "Business": {"fare": 9800.0, "available_seats": 8},
                },
                "is_demo_inventory": True,
                "created_at": now_iso,
            },
            {
                "airline": "BlueJet Air (Demo)",
                "flight_number": "BJ-219",
                "departure_city": "Hyderabad",
                "arrival_city": "Bengaluru",
                "departure_date": dates[0],
                "runs_daily": True,
                "departure_time": "18:45",
                "arrival_time": "20:05",
                "duration": "1h 20m",
                "stops": "Non-stop",
                "baggage": "15 kg Check-in + 7 kg Cabin",
                "classes": {
                    "Economy": {"fare": 3190.0, "available_seats": 29},
                    "Business": {"fare": 8900.0, "available_seats": 6},
                },
                "is_demo_inventory": True,
                "created_at": now_iso,
            },
            {
                "airline": "Vistara Cloud (Demo)",
                "flight_number": "VC-881",
                "departure_city": "Delhi",
                "arrival_city": "Mumbai",
                "departure_date": dates[0],
                "runs_daily": True,
                "departure_time": "09:30",
                "arrival_time": "11:45",
                "duration": "2h 15m",
                "stops": "Non-stop",
                "baggage": "20 kg Check-in + 7 kg Cabin",
                "classes": {
                    "Economy": {"fare": 5100.0, "available_seats": 55},
                    "Premium Economy": {"fare": 7400.0, "available_seats": 20},
                    "Business": {"fare": 14500.0, "available_seats": 10},
                },
                "is_demo_inventory": True,
                "created_at": now_iso,
            },
            {
                "airline": "IndiSky Express (Demo)",
                "flight_number": "IX-107",
                "departure_city": "Mumbai",
                "arrival_city": "Goa",
                "departure_date": dates[0],
                "runs_daily": True,
                "departure_time": "13:10",
                "arrival_time": "14:25",
                "duration": "1h 15m",
                "stops": "Non-stop",
                "baggage": "15 kg Check-in + 7 kg Cabin",
                "classes": {
                    "Economy": {"fare": 3890.0, "available_seats": 36},
                    "Business": {"fare": 9200.0, "available_seats": 6},
                },
                "is_demo_inventory": True,
                "created_at": now_iso,
            },
            {
                "airline": "SkyIndia Airways (Demo)",
                "flight_number": "SI-615",
                "departure_city": "Bengaluru",
                "arrival_city": "Delhi",
                "departure_date": dates[0],
                "runs_daily": True,
                "departure_time": "15:20",
                "arrival_time": "18:05",
                "duration": "2h 45m",
                "stops": "Non-stop",
                "baggage": "15 kg Check-in + 7 kg Cabin",
                "classes": {
                    "Economy": {"fare": 5650.0, "available_seats": 48},
                    "Premium Economy": {"fare": 8100.0, "available_seats": 18},
                    "Business": {"fare": 15200.0, "available_seats": 8},
                },
                "is_demo_inventory": True,
                "created_at": now_iso,
            },
        ]
        for fl in flights_data:
            db.flights.update_one({"flight_number": fl["flight_number"]}, {"$setOnInsert": fl}, upsert=True)

    # 7. Seed hotels
    if force or db.hotels.count_documents({}) == 0:
        hotels_data = [
            {
                "name": "The Azure Grand Bengaluru (Demo)",
                "destination": "Bengaluru",
                "location": "MG Road, Central Business District",
                "rating": 4.7,
                "image_url": "/images/hotel-bengaluru.svg",
                "facilities": ["Free Wi-Fi", "Infinity Pool", "Breakfast Included", "Spa", "Airport Shuttle"],
                "room_types": [
                    {"type": "Deluxe King", "price_per_night": 4200.0, "available_rooms": 14, "max_guests": 2},
                    {"type": "Executive Suite", "price_per_night": 7600.0, "available_rooms": 6, "max_guests": 3},
                ],
                "is_demo_inventory": True,
                "created_at": now_iso,
            },
            {
                "name": "Marine Bay Horizon Hotel (Demo)",
                "destination": "Mumbai",
                "location": "Marine Drive, South Mumbai",
                "rating": 4.8,
                "image_url": "/images/hotel-mumbai.svg",
                "facilities": ["Sea View", "Free Wi-Fi", "Gym", "Rooftop Dining", "24/7 Concierge"],
                "room_types": [
                    {"type": "City View Room", "price_per_night": 5400.0, "available_rooms": 12, "max_guests": 2},
                    {"type": "Oceanfront Suite", "price_per_night": 9800.0, "available_rooms": 5, "max_guests": 4},
                ],
                "is_demo_inventory": True,
                "created_at": now_iso,
            },
            {
                "name": "Royal Heritage Haveli (Demo)",
                "destination": "Jaipur",
                "location": "MI Road, Pink City",
                "rating": 4.6,
                "image_url": "/images/hotel-jaipur.svg",
                "facilities": ["Courtyard Pool", "Cultural Dining", "Free Wi-Fi", "Free Parking"],
                "room_types": [
                    {"type": "Heritage Standard", "price_per_night": 3400.0, "available_rooms": 18, "max_guests": 2},
                    {"type": "Royal Maharaja Suite", "price_per_night": 6900.0, "available_rooms": 4, "max_guests": 3},
                ],
                "is_demo_inventory": True,
                "created_at": now_iso,
            },
            {
                "name": "Palm Coast Beach Resort (Demo)",
                "destination": "Goa",
                "location": "Candolim Beach Road, North Goa",
                "rating": 4.5,
                "image_url": "/images/hotel-goa.svg",
                "facilities": ["Beach Access", "Poolside Bar", "Free Wi-Fi", "Breakfast Included"],
                "room_types": [
                    {"type": "Garden Cabana", "price_per_night": 4800.0, "available_rooms": 15, "max_guests": 2},
                    {"type": "Sea-Facing Villa", "price_per_night": 8900.0, "available_rooms": 5, "max_guests": 4},
                ],
                "is_demo_inventory": True,
                "created_at": now_iso,
            },
            {
                "name": "Capital Crest Suites (Demo)",
                "destination": "Delhi",
                "location": "Connaught Place, New Delhi",
                "rating": 4.4,
                "image_url": "/images/hotel-delhi.svg",
                "facilities": ["Metro Access", "Business Lounge", "Free Wi-Fi", "Breakfast Included"],
                "room_types": [
                    {"type": "Superior Twin", "price_per_night": 3900.0, "available_rooms": 16, "max_guests": 2},
                    {"type": "Club Suite", "price_per_night": 7200.0, "available_rooms": 7, "max_guests": 3},
                ],
                "is_demo_inventory": True,
                "created_at": now_iso,
            },
        ]
        db.hotels.insert_many(hotels_data)

    # 8. Seed initial sample reviews
    if force or db.reviews.count_documents({}) == 0:
        sample_hotel = db.hotels.find_one({})
        sample_bus = db.buses.find_one({})
        sample_passenger = db.passengers.find_one({})
        if sample_hotel and sample_passenger:
            db.reviews.insert_one(
                {
                    "service_type": "hotel",
                    "service_id": str(sample_hotel["_id"]),
                    "passenger_id": str(sample_passenger["_id"]),
                    "passenger_name": sample_passenger["full_name"],
                    "rating": 5,
                    "comment": "Clean rooms, smooth check-in, and helpful concierge team.",
                    "created_at": now_iso,
                }
            )
        if sample_bus and sample_passenger:
            db.reviews.insert_one(
                {
                    "service_type": "bus",
                    "service_id": str(sample_bus["_id"]),
                    "passenger_id": str(sample_passenger["_id"]),
                    "passenger_name": sample_passenger["full_name"],
                    "rating": 5,
                    "comment": "Punctual overnight coach with comfortable sleeper berths.",
                    "created_at": now_iso,
                }
            )

"""MongoDB database connection, collection accessors, and index setup."""

from typing import Optional
from bson import ObjectId
from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.errors import PyMongoError
from backend.config import Config

_client: Optional[MongoClient] = None
_db = None
_is_mock = False


def get_db():
    """Return the active MongoDB database instance, initializing if needed."""
    global _client, _db, _is_mock
    if _db is not None:
        return _db

    if Config.USE_MONGOMOCK_FALLBACK:
        import mongomock

        _client = mongomock.MongoClient()
        _db = _client[Config.MONGO_DB_NAME]
        _is_mock = True
        ensure_indexes(_db)
        return _db

    _client = MongoClient(Config.MONGO_URI, serverSelectionTimeoutMS=5000)
    # Verify live connection
    _client.admin.command("ping")
    _db = _client[Config.MONGO_DB_NAME]
    _is_mock = False
    ensure_indexes(_db)
    return _db


def set_test_db(db_instance, is_mock: bool = True):
    """Inject a custom database instance (used by automated tests)."""
    global _db, _is_mock
    _db = db_instance
    _is_mock = is_mock
    ensure_indexes(_db)


def is_mock_db() -> bool:
    """Return True if running against mongomock instead of a live mongod."""
    return _is_mock


def ensure_indexes(db):
    """Create unique and search indexes across all 10 required collections."""
    # 1. passengers
    db.passengers.create_index([("email", ASCENDING)], unique=True, name="uniq_passenger_email")
    db.passengers.create_index([("full_name", ASCENDING)], name="idx_passenger_name")

    # 2. administrators
    db.administrators.create_index([("email", ASCENDING)], unique=True, name="uniq_admin_email")

    # 3. bus_operators
    db.bus_operators.create_index([("name", ASCENDING)], unique=True, name="uniq_bus_operator_name")

    # 4. buses
    db.buses.create_index(
        [("from_city", ASCENDING), ("to_city", ASCENDING), ("journey_date", ASCENDING)],
        name="idx_bus_route_date",
    )
    db.buses.create_index([("operator_id", ASCENDING)], name="idx_bus_operator")
    db.buses.create_index([("price", ASCENDING)], name="idx_bus_price")

    # 5. trains
    db.trains.create_index(
        [("source_station", ASCENDING), ("destination_station", ASCENDING)],
        name="idx_train_route",
    )
    db.trains.create_index([("train_number", ASCENDING)], unique=True, name="uniq_train_number")

    # 6. flights
    db.flights.create_index(
        [("departure_city", ASCENDING), ("arrival_city", ASCENDING)],
        name="idx_flight_route",
    )
    db.flights.create_index([("flight_number", ASCENDING)], unique=True, name="uniq_flight_number")

    # 7. hotels
    db.hotels.create_index([("destination", ASCENDING)], name="idx_hotel_destination")
    db.hotels.create_index([("name", ASCENDING)], name="idx_hotel_name")

    # 8. bookings
    db.bookings.create_index([("booking_id", ASCENDING)], unique=True, name="uniq_booking_id")
    db.bookings.create_index(
        [("passenger_id", ASCENDING), ("created_at", DESCENDING)],
        name="idx_booking_passenger_date",
    )
    db.bookings.create_index([("service_type", ASCENDING)], name="idx_booking_service_type")
    db.bookings.create_index([("booking_status", ASCENDING)], name="idx_booking_status")
    db.bookings.create_index([("payment_status", ASCENDING)], name="idx_booking_payment_status")

    # 9. payments
    db.payments.create_index([("transaction_id", ASCENDING)], unique=True, name="uniq_payment_txn")
    db.payments.create_index([("booking_id", ASCENDING)], name="idx_payment_booking_id")
    db.payments.create_index([("passenger_id", ASCENDING)], name="idx_payment_passenger_id")

    # 10. reviews
    db.reviews.create_index(
        [("service_type", ASCENDING), ("service_id", ASCENDING)],
        name="idx_review_service",
    )
    db.reviews.create_index([("passenger_id", ASCENDING)], name="idx_review_passenger")


def serialize_doc(doc):
    """Convert MongoDB ObjectId fields into JSON-safe strings recursively."""
    if doc is None:
        return None
    if isinstance(doc, list):
        return [serialize_doc(item) for item in doc]
    if isinstance(doc, dict):
        out = {}
        for k, v in doc.items():
            if isinstance(v, ObjectId):
                out[k] = str(v)
            elif isinstance(v, (dict, list)):
                out[k] = serialize_doc(v)
            else:
                out[k] = v
        return out
    if isinstance(doc, ObjectId):
        return str(doc)
    return doc


def to_object_id(val: str) -> Optional[ObjectId]:
    """Safely parse a string into an ObjectId, returning None if invalid."""
    try:
        return ObjectId(val)
    except Exception:
        return None

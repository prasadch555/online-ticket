"""Automated end-to-end tests for VoyageHub Multi-Mode Travel Booking System."""

import os
import sys
import mongomock
import pytest

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from backend.app import create_app  # noqa: E402
from backend.database import set_test_db  # noqa: E402
from backend.seed import seed_database  # noqa: E402


@pytest.fixture()
def client():
    """Create a Flask test client backed by a fresh isolated MongoDB database."""
    mock_client = mongomock.MongoClient()
    db = mock_client["test_multi_mode_travel_db"]
    set_test_db(db, is_mock=True)
    seed_database(db, force=True)

    app = create_app(init_db=False)
    app.config["TESTING"] = True
    with app.test_client() as test_client:
        yield test_client


def _csrf(client):
    res = client.get("/api/auth/csrf")
    assert res.status_code == 200
    return res.get_json()["csrf_token"]


def test_passenger_auth_and_profile_flow(client):
    csrf = _csrf(client)
    # 1. Register new passenger
    reg = client.post(
        "/api/auth/register",
        headers={"X-CSRF-Token": csrf},
        json={
            "full_name": "Priya Nair",
            "email": "priya@example.com",
            "phone": "+91 9876543210",
            "city": "Kochi",
            "password": "Password123",
            "confirm_password": "Password123",
        },
    )
    assert reg.status_code == 201

    # 2. Prevent duplicate email registration
    dup = client.post(
        "/api/auth/register",
        headers={"X-CSRF-Token": csrf},
        json={
            "full_name": "Priya Two",
            "email": "priya@example.com",
            "phone": "+91 9876543211",
            "password": "Password123",
            "confirm_password": "Password123",
        },
    )
    assert dup.status_code == 409

    # 3. Profile update & password change
    upd = client.put(
        "/api/passenger/profile",
        headers={"X-CSRF-Token": csrf},
        json={"full_name": "Priya Menon", "phone": "+91 9876500000", "city": "Bengaluru"},
    )
    assert upd.status_code == 200
    assert upd.get_json()["profile"]["full_name"] == "Priya Menon"

    pwd = client.put(
        "/api/passenger/password",
        headers={"X-CSRF-Token": csrf},
        json={
            "current_password": "Password123",
            "new_password": "NewPassword456",
            "confirm_password": "NewPassword456",
        },
    )
    assert pwd.status_code == 200

    # 4. Logout & re-login with new password
    out = client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf})
    assert out.status_code == 200
    new_csrf = out.get_json()["csrf_token"]

    login = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": new_csrf},
        json={"email": "priya@example.com", "password": "NewPassword456"},
    )
    assert login.status_code == 200


def test_bus_booking_atomic_seat_lock_payment_and_pdf(client):
    csrf = _csrf(client)
    login = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": csrf},
        json={"email": "demo.passenger@voyagehub.local", "password": "Passenger@123"},
    )
    assert login.status_code == 200

    # Search AC Sleeper buses from Hyderabad to Bengaluru
    res = client.get("/api/buses/search?from=Hyderabad&to=Bengaluru&ac=ac&seat_style=sleeper")
    assert res.status_code == 200
    buses = res.get_json()["buses"]
    assert len(buses) >= 1
    bus = buses[0]
    avail_seats = [s for s in bus["seat_layout"] if s not in bus["booked_seats"]]
    chosen = avail_seats[:2]

    # Create booking
    bk = client.post(
        "/api/bookings",
        headers={"X-CSRF-Token": csrf},
        json={
            "service_type": "bus",
            "service_id": bus["_id"],
            "selected_seats": chosen,
            "passengers": [
                {"name": "Aarav Sharma", "age": 28, "gender": "Male"},
                {"name": "Meera Sharma", "age": 26, "gender": "Female"},
            ],
        },
    )
    assert bk.status_code == 201
    booking_id = bk.get_json()["booking"]["booking_id"]

    # Duplicate seat booking must fail with 409
    dup_bk = client.post(
        "/api/bookings",
        headers={"X-CSRF-Token": csrf},
        json={
            "service_type": "bus",
            "service_id": bus["_id"],
            "selected_seats": [chosen[0]],
            "passengers": [{"name": "Test User", "age": 30, "gender": "Male"}],
        },
    )
    assert dup_bk.status_code == 409

    # Create payment order & verify simulated payment
    ord_res = client.post(
        "/api/payments/create-order",
        headers={"X-CSRF-Token": csrf},
        json={"booking_id": booking_id, "payment_method": "UPI"},
    )
    assert ord_res.status_code == 200
    order = ord_res.get_json()["order"]

    pay_res = client.post(
        "/api/payments/verify",
        headers={"X-CSRF-Token": csrf},
        json={
            "booking_id": booking_id,
            "order_id": order["order_id"],
            "gateway": order["gateway"],
            "payment_method": "UPI",
            "upi_id": "aarav@demo",
            "simulate_outcome": "success",
        },
    )
    assert pay_res.status_code == 200
    assert pay_res.get_json()["booking"]["booking_status"] == "Confirmed"

    # Download PDF ticket
    pdf_res = client.get(f"/api/bookings/{booking_id}/ticket")
    assert pdf_res.status_code == 200
    assert pdf_res.mimetype == "application/pdf"
    assert pdf_res.data.startswith(b"%PDF-")


def test_train_flight_hotel_and_cancellation(client):
    csrf = _csrf(client)
    client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": csrf},
        json={"email": "demo.passenger@voyagehub.local", "password": "Passenger@123"},
    )

    # Train search & booking
    tr_res = client.get("/api/trains/search?source=Hyderabad&destination=Bengaluru")
    assert tr_res.status_code == 200
    train = tr_res.get_json()["trains"][0]
    tr_bk = client.post(
        "/api/bookings",
        headers={"X-CSRF-Token": csrf},
        json={
            "service_type": "train",
            "service_id": train["_id"],
            "travel_class": "3A",
            "passengers": [{"name": "Aarav Sharma", "age": 28, "gender": "Male"}],
        },
    )
    assert tr_bk.status_code == 201

    # Flight search & round-trip booking
    fl_res = client.get("/api/flights/search?departure_city=Hyderabad&arrival_city=Bengaluru&travel_class=Economy")
    assert fl_res.status_code == 200
    flight = fl_res.get_json()["flights"][0]
    fl_bk = client.post(
        "/api/bookings",
        headers={"X-CSRF-Token": csrf},
        json={
            "service_type": "flight",
            "service_id": flight["_id"],
            "travel_class": "Economy",
            "departure_date": "2026-12-10",
            "return_date": "2026-12-14",
            "passengers": [{"name": "Aarav Sharma", "age": 28, "gender": "Male"}],
        },
    )
    assert fl_bk.status_code == 201
    assert fl_bk.get_json()["booking"]["total_amount"] == flight["classes"]["Economy"]["fare"] * 2

    # Hotel search, booking, and cancellation releasing rooms
    ht_res = client.get("/api/hotels/search?destination=Bengaluru")
    assert ht_res.status_code == 200
    hotel = ht_res.get_json()["hotels"][0]
    room_type = hotel["room_types"][0]["type"]
    initial_rooms = hotel["room_types"][0]["available_rooms"]

    ht_bk = client.post(
        "/api/bookings",
        headers={"X-CSRF-Token": csrf},
        json={
            "service_type": "hotel",
            "service_id": hotel["_id"],
            "room_type": room_type,
            "check_in": "2026-12-10",
            "check_out": "2026-12-13",
            "rooms_count": 2,
            "guests_count": 2,
            "passengers": [{"name": "Aarav Sharma"}],
        },
    )
    assert ht_bk.status_code == 201
    hb_id = ht_bk.get_json()["booking"]["booking_id"]
    assert ht_bk.get_json()["booking"]["total_amount"] == hotel["room_types"][0]["price_per_night"] * 2 * 3

    # Cancel and verify room count restored
    cancel = client.post(f"/api/bookings/{hb_id}/cancel", headers={"X-CSRF-Token": csrf})
    assert cancel.status_code == 200
    hotel_after = client.get(f"/api/hotels/{hotel['_id']}").get_json()["hotel"]
    assert hotel_after["room_types"][0]["available_rooms"] == initial_rooms


def test_role_protection_and_admin_operations(client):
    csrf = _csrf(client)
    # Unauthorized access blocked
    assert client.get("/api/admin/dashboard").status_code == 401
    assert client.get("/admin_dashboard.html").status_code == 302

    # Passenger blocked from admin API
    client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": csrf},
        json={"email": "demo.passenger@voyagehub.local", "password": "Passenger@123"},
    )
    assert client.get("/api/admin/dashboard").status_code == 403

    # Admin login
    adm_login = client.post(
        "/api/auth/admin/login",
        headers={"X-CSRF-Token": csrf},
        json={"email": "admin@voyagehub.local", "password": "Admin@12345"},
    )
    assert adm_login.status_code == 200

    dash = client.get("/api/admin/dashboard")
    assert dash.status_code == 200
    assert dash.get_json()["metrics"]["total_passengers"] >= 1

    # Admin creates new bus & reports work
    new_bus = client.post(
        "/api/admin/buses",
        headers={"X-CSRF-Token": csrf},
        json={
            "operator_name": "Orange Travels (Demo)",
            "from_city": "Pune",
            "to_city": "Goa",
            "journey_date": "2026-12-20",
            "departure_time": "21:00",
            "arrival_time": "06:30",
            "seat_style": "Sleeper",
            "price": 1450,
        },
    )
    assert new_bus.status_code == 201
    assert client.get("/api/admin/reports").status_code == 200

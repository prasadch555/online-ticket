# VoyageHub — Multi-Mode Travel Booking & Management System

A full-stack travel reservation platform built with **HTML5, CSS3, JavaScript, Bootstrap 5, Python Flask REST APIs, and MongoDB (PyMongo)** supporting four travel modes (**Bus, Train, Flight, and Hotels**), centralized checkout, PDF e-ticket generation, and separate Passenger & Administrator portals.

---

## Architecture & Technology Stack

- **Frontend:** HTML5, CSS3, JavaScript (ES6+), Bootstrap 5.3, Bootstrap Icons
- **Backend:** Python 3.12, Flask 3.1, Flask REST APIs, Flask Sessions
- **Database:** MongoDB + PyMongo (10 collections with unique & search indexes)
- **Security:** Werkzeug password hashing (`scrypt`/`pbkdf2`), session cookies (`HttpOnly`, `SameSite=Lax`), CSRF protection (`X-CSRF-Token`), role-based authorization (`passenger` vs `admin`), server-side input validation
- **PDF Generation:** ReportLab (`GET /api/bookings/<booking_id>/ticket`)
- **Payment Integration:** Razorpay / Stripe test mode when credentials are set in `.env`; clearly identified **Simulated Demonstration Payment Mode** when gateway keys are not provided

---

## Project Folder Structure

```text
Multi_Mode_Travel_Booking/
├── frontend/
│   ├── index.html
│   ├── login.html
│   ├── register.html
│   ├── admin_login.html
│   ├── passenger_dashboard.html
│   ├── bus.html
│   ├── train.html
│   ├── flight.html
│   ├── hotel.html
│   ├── bookings.html
│   ├── payment.html
│   ├── confirmation.html
│   ├── profile.html
│   ├── admin_dashboard.html
│   ├── about.html
│   ├── contact.html
│   ├── css/styles.css
│   ├── js/
│   └── images/
├── backend/
│   ├── app.py
│   ├── config.py
│   ├── database.py
│   ├── seed.py
│   ├── routes/
│   │   ├── auth.py
│   │   ├── passenger.py
│   │   ├── admin.py
│   │   ├── bus.py
│   │   ├── train.py
│   │   ├── flight.py
│   │   ├── hotel.py
│   │   ├── booking.py
│   │   ├── payment.py
│   │   └── review.py
│   ├── services/
│   │   ├── booking_service.py
│   │   ├── payment_service.py
│   │   └── pdf_service.py
│   └── utils/
│       ├── auth_utils.py
│       ├── csrf.py
│       └── validators.py
├── tests/
│   └── test_app.py
├── requirements.txt
├── .env.example
└── README.md
```

---

## MongoDB Collections

1. `passengers` (unique index on `email`)
2. `administrators` (unique index on `email`)
3. `bus_operators` (unique index on `name`)
4. `buses` (indexes on `from_city`, `to_city`, `journey_date`, `operator_id`, `price`)
5. `trains` (unique index on `train_number`, index on `source_station`, `destination_station`)
6. `flights` (unique index on `flight_number`, index on `departure_city`, `arrival_city`)
7. `hotels` (indexes on `destination`, `name`)
8. `bookings` (unique index on `booking_id`, indexes on `passenger_id`, `service_type`, `booking_status`)
9. `payments` (unique index on `transaction_id`, indexes on `booking_id`, `passenger_id`)
10. `reviews` (indexes on `service_type`, `service_id`, `passenger_id`)

Atomic seat and room allocation uses MongoDB `find_one_and_update` to prevent duplicate seat bookings and overselling.

---

## Setup & Execution Instructions

### 1. Install Python Dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure Environment Variables
Copy `.env.example` to `.env` and customize values if needed:
```bash
cp .env.example .env
```
Ensure MongoDB is running on `mongodb://localhost:27017/` (or update `MONGO_URI` in `.env`).

### 3. Run the Application
From the `Multi_Mode_Travel_Booking/` root directory:
```bash
python -m backend.app
```
On first startup, `backend/seed.py` automatically creates all MongoDB indexes and seeds sample demonstration inventory, a demo passenger account, and a default administrator account.

Open **http://127.0.0.1:5000** in your browser.

---

## Default Demonstration Credentials

- **Demo Passenger:** `demo.passenger@voyagehub.local` / `Passenger@123`
- **Default Administrator:** `admin@voyagehub.local` / `Admin@12345` *(via `/admin_login.html`)*

---

## Running Automated Tests

```bash
pytest -v
```

---

## Demonstration Limitations & Disclaimers

- **Sample Inventory:** All preloaded buses, trains, flights, and hotels are demonstration records stored in MongoDB. No live external airline, hotel, or railway reservation API (e.g., IRCTC) is connected.
- **Payment Mode:** If `RAZORPAY_KEY_ID`/`RAZORPAY_KEY_SECRET` or `STRIPE_SECRET_KEY` are not configured in `.env`, payments operate in **Simulated Demonstration Mode** and are recorded separately from gateway-verified payments in the admin revenue report.

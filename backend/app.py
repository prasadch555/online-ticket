"""Flask application factory and static frontend server."""

import os
from flask import Flask, jsonify, redirect, request, send_from_directory, session
from backend.config import Config
from backend.database import get_db, is_mock_db
from backend.routes.admin import admin_bp
from backend.routes.auth import auth_bp
from backend.routes.booking import booking_bp
from backend.routes.bus import bus_bp
from backend.routes.flight import flight_bp
from backend.routes.hotel import hotel_bp
from backend.routes.passenger import passenger_bp
from backend.routes.payment import payment_bp
from backend.routes.review import review_bp
from backend.routes.train import train_bp
from backend.seed import seed_database


def create_app(init_db: bool = True) -> Flask:
    """Create and configure the Flask application."""
    app = Flask(
        __name__,
        static_folder=Config.FRONTEND_DIR,
        static_url_path="",
    )
    app.config.from_object(Config)

    # Register REST API Blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(passenger_bp)
    app.register_blueprint(bus_bp)
    app.register_blueprint(train_bp)
    app.register_blueprint(flight_bp)
    app.register_blueprint(hotel_bp)
    app.register_blueprint(booking_bp)
    app.register_blueprint(payment_bp)
    app.register_blueprint(review_bp)
    app.register_blueprint(admin_bp)

    if init_db:
        db = get_db()
        seed_database(db)

    @app.get("/api/health")
    def health():
        db = get_db()
        return jsonify(
            {
                "success": True,
                "status": "ok",
                "database": db.name,
                "mock_mode": is_mock_db(),
            }
        )

    # Protected page guards for HTML routes
    @app.get("/admin_dashboard.html")
    def serve_admin_dashboard():
        if session.get("role") != "admin":
            return redirect("/admin_login.html")
        return send_from_directory(Config.FRONTEND_DIR, "admin_dashboard.html")

    @app.get("/passenger_dashboard.html")
    @app.get("/bookings.html")
    @app.get("/profile.html")
    @app.get("/payment.html")
    @app.get("/confirmation.html")
    def serve_protected_passenger_pages():
        if session.get("role") != "passenger":
            return redirect("/login.html")
        page = os.path.basename(os.path.normpath(request.path.lstrip("/")))
        return send_from_directory(Config.FRONTEND_DIR, page)

    @app.get("/")
    def index():
        return send_from_directory(Config.FRONTEND_DIR, "index.html")

    @app.get("/<path:filename>")
    def serve_frontend(filename: str):
        full_path = os.path.join(Config.FRONTEND_DIR, filename)
        if os.path.isfile(full_path):
            return send_from_directory(Config.FRONTEND_DIR, filename)
        return send_from_directory(Config.FRONTEND_DIR, "index.html")

    @app.errorhandler(404)
    def not_found(_err):
        if request.path.startswith("/api/"):
            return jsonify({"success": False, "error": "API endpoint not found."}), 404
        return send_from_directory(Config.FRONTEND_DIR, "index.html"), 404

    @app.errorhandler(500)
    def server_error(err):
        return jsonify({"success": False, "error": f"Internal server error: {err}"}), 500

    return app


if __name__ == "__main__":
    application = create_app(init_db=True)
    application.run(host="127.0.0.1", port=Config.PORT, debug=Config.DEBUG)

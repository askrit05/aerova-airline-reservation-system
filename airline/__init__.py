import re
import sqlite3
from datetime import date, datetime
from pathlib import Path
from secrets import token_hex

from flask import Flask, current_app, g, jsonify, render_template, request

from .database import init_db
from .ml import predict_fare

PASSENGER_LIMIT = 9
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def create_app(test_config=None):
    app = Flask(
        __name__,
        static_folder="../static",
        template_folder="../templates",
        instance_relative_config=True,
    )
    app.config.from_mapping(
        SECRET_KEY="local-demo-key-change-before-deployment",
        DATABASE=str(Path(app.instance_path) / "airline.sqlite3"),
    )
    if test_config:
        app.config.update(test_config)

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    with app.app_context():
        init_db()

    @app.teardown_appcontext
    def close_db(_error=None):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    @app.get("/")
    def home():
        return render_template("index.html")

    @app.get("/api/airports")
    def airports():
        rows = get_db().execute(
            "SELECT code, city, name FROM airports ORDER BY city"
        ).fetchall()
        return jsonify([dict(row) for row in rows])

    @app.get("/api/search")
    def search_flights():
        origin = request.args.get("origin", "").strip().upper()
        destination = request.args.get("destination", "").strip().upper()
        travel_date = request.args.get("date", "").strip()
        passengers = parse_passenger_count(request.args.get("passengers", "1"))

        if not origin or not destination or not travel_date:
            return api_error("Choose an origin, destination, and travel date.", 400)
        if origin == destination:
            return api_error("Origin and destination must be different.", 400)
        if passengers is None:
            return api_error(f"Passenger count must be between 1 and {PASSENGER_LIMIT}.", 400)
        try:
            requested_date = date.fromisoformat(travel_date)
        except ValueError:
            return api_error("Travel date must use YYYY-MM-DD format.", 400)
        if requested_date < date.today():
            return api_error("Travel date cannot be in the past.", 400)

        db = get_db()
        airport_codes = {
            row["code"]
            for row in db.execute(
                "SELECT code FROM airports WHERE code IN (?, ?)",
                (origin, destination),
            ).fetchall()
        }
        if airport_codes != {origin, destination}:
            return api_error("Choose airports from the available list.", 400)

        rows = db.execute(
            """
            SELECT f.*, a.city AS origin_city, b.city AS destination_city
            FROM flights f
            JOIN airports a ON a.code = f.origin
            JOIN airports b ON b.code = f.destination
            WHERE f.origin = ? AND f.destination = ?
              AND date(f.departure_at) = ? AND f.departure_at >= ?
              AND f.seats_available >= ?
            ORDER BY f.departure_at
            """,
            (
                origin,
                destination,
                travel_date,
                datetime.now().isoformat(timespec="minutes"),
                passengers,
            ),
        ).fetchall()
        flights = [flight_summary(row, passengers) for row in rows]
        if flights:
            score_recommendations(flights)
            best = min(flights, key=lambda flight: flight["recommendation_score"])
            best["is_recommended"] = True
            best["recommendation_label"] = "Best overall"
        return jsonify({"flights": flights, "count": len(flights)})

    @app.post("/api/bookings")
    def create_booking():
        payload = request.get_json(silent=True) or {}
        passenger_name = str(payload.get("passenger_name", "")).strip()
        email = str(payload.get("email", "")).strip().lower()
        flight_id = payload.get("flight_id")
        passengers = parse_passenger_count(payload.get("passengers", 1))

        if not passenger_name or len(passenger_name) > 100:
            return api_error("Enter a passenger name (up to 100 characters).", 400)
        if not EMAIL_PATTERN.fullmatch(email):
            return api_error("Enter a valid email address.", 400)
        if isinstance(flight_id, bool) or not str(flight_id).isdigit():
            return api_error("Choose a valid flight.", 400)
        if passengers is None:
            return api_error(f"Passenger count must be between 1 and {PASSENGER_LIMIT}.", 400)

        db = get_db()
        flight = db.execute("SELECT * FROM flights WHERE id = ?", (int(flight_id),)).fetchone()
        if flight is None:
            return api_error("That flight could not be found.", 404)

        try:
            departure = datetime.fromisoformat(flight["departure_at"])
        except ValueError:
            current_app.logger.exception("Invalid departure timestamp for flight %s", flight_id)
            return api_error("This flight has an invalid schedule.", 500)
        days_before = max((departure.date() - date.today()).days, 0)
        occupancy = (flight["capacity"] - flight["seats_available"]) / flight["capacity"]
        fare = predict_fare(
            flight["distance_km"],
            days_before,
            occupancy,
            departure.hour,
            departure.weekday() >= 5,
        )
        total_amount = round(fare * passengers, 2)

        try:
            db.execute("BEGIN IMMEDIATE")
            reserved = db.execute(
                """
                UPDATE flights
                SET seats_available = seats_available - ?
                WHERE id = ? AND seats_available >= ?
                """,
                (passengers, int(flight_id), passengers),
            )
            if reserved.rowcount != 1:
                db.rollback()
                return api_error("Not enough seats remain on this flight.", 409)

            pnr = token_hex(3).upper()
            db.execute(
                """
                INSERT INTO bookings
                    (pnr, flight_id, passenger_name, email, passengers,
                     total_amount, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 'CONFIRMED', ?)
                """,
                (
                    pnr,
                    int(flight_id),
                    passenger_name,
                    email,
                    passengers,
                    total_amount,
                    datetime.now().isoformat(timespec="seconds"),
                ),
            )
            db.commit()
        except sqlite3.IntegrityError:
            db.rollback()
            current_app.logger.exception("Could not save booking for flight %s", flight_id)
            return api_error("The booking could not be saved. Please try again.", 500)

        return jsonify(
            {
                "pnr": pnr,
                "status": "CONFIRMED",
                "passenger_name": passenger_name,
                "passengers": passengers,
                "total_amount": total_amount,
                "currency": "USD",
                "message": "Reservation confirmed. Save your booking reference.",
            }
        ), 201

    @app.get("/api/bookings")
    def lookup_booking():
        pnr = request.args.get("pnr", "").strip().upper()
        email = request.args.get("email", "").strip().lower()
        if not pnr or not EMAIL_PATTERN.fullmatch(email):
            return api_error("Enter a booking reference and the email used to reserve.", 400)

        row = get_db().execute(
            """
            SELECT b.pnr, b.passenger_name, b.email, b.passengers, b.total_amount,
                   b.status, b.created_at, f.flight_number, f.origin, f.destination,
                   f.departure_at, f.arrival_at
            FROM bookings b
            JOIN flights f ON f.id = b.flight_id
            WHERE b.pnr = ? AND b.email = ?
            """,
            (pnr, email),
        ).fetchone()
        if row is None:
            return api_error("No booking matches that reference and email.", 404)
        return jsonify(dict(row))

    @app.post("/api/bookings/<pnr>/cancel")
    def cancel_booking(pnr):
        payload = request.get_json(silent=True) or {}
        email = str(payload.get("email", "")).strip().lower()
        if not EMAIL_PATTERN.fullmatch(email):
            return api_error("Enter the email used to make the reservation.", 400)

        db = get_db()
        try:
            db.execute("BEGIN IMMEDIATE")
            booking = db.execute(
                "SELECT flight_id, passengers, status FROM bookings WHERE pnr = ? AND email = ?",
                (pnr.strip().upper(), email),
            ).fetchone()
            if booking is None:
                db.rollback()
                return api_error("No booking matches that reference and email.", 404)
            if booking["status"] != "CONFIRMED":
                db.rollback()
                return api_error("This reservation has already been cancelled.", 409)

            db.execute(
                "UPDATE bookings SET status = 'CANCELLED' WHERE pnr = ?",
                (pnr.strip().upper(),),
            )
            db.execute(
                "UPDATE flights SET seats_available = seats_available + ? WHERE id = ?",
                (booking["passengers"], booking["flight_id"]),
            )
            db.commit()
        except sqlite3.Error:
            db.rollback()
            current_app.logger.exception("Could not cancel booking %s", pnr)
            return api_error("The cancellation could not be completed. Please try again.", 500)

        return jsonify({"pnr": pnr.strip().upper(), "status": "CANCELLED"})

    return app


def get_db():
    if "db" not in g:
        db = sqlite3.connect(current_app.config["DATABASE"], timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("PRAGMA busy_timeout = 10000")
        g.db = db
    return g.db


def parse_passenger_count(value):
    try:
        passengers = int(value)
    except (TypeError, ValueError):
        return None
    if not 1 <= passengers <= PASSENGER_LIMIT:
        return None
    return passengers


def api_error(message, status):
    return jsonify({"error": message}), status


def flight_summary(row, passengers):
    departure = datetime.fromisoformat(row["departure_at"])
    arrival = datetime.fromisoformat(row["arrival_at"])
    days_before = max((departure.date() - date.today()).days, 0)
    occupancy = (row["capacity"] - row["seats_available"]) / row["capacity"]
    fare = predict_fare(
        row["distance_km"],
        days_before,
        occupancy,
        departure.hour,
        departure.weekday() >= 5,
    )
    carbon_kg = round(row["distance_km"] * 0.09, 1)
    return {
        "id": row["id"],
        "flight_number": row["flight_number"],
        "origin": row["origin"],
        "destination": row["destination"],
        "origin_city": row["origin_city"],
        "destination_city": row["destination_city"],
        "departure_at": row["departure_at"],
        "arrival_at": row["arrival_at"],
        "duration_min": int((arrival - departure).total_seconds() // 60),
        "seats_left": row["seats_available"],
        "predicted_fare": round(fare, 2),
        "estimated_total": round(fare * passengers, 2),
        "carbon_kg": carbon_kg,
        "recommendation_score": 0.0,
        "is_recommended": False,
        "recommendation_label": "",
    }


def score_recommendations(flights):
    if not flights:
        return
    highest_fare = max(flight["predicted_fare"] for flight in flights) or 1
    longest = max(flight["duration_min"] for flight in flights) or 1
    highest_carbon = max(flight["carbon_kg"] for flight in flights) or 1
    for flight in flights:
        flight["recommendation_score"] = round(
            0.55 * flight["predicted_fare"] / highest_fare
            + 0.30 * flight["duration_min"] / longest
            + 0.15 * flight["carbon_kg"] / highest_carbon,
            4,
        )

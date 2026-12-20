from datetime import date, datetime, time, timedelta

from flask import current_app

AIRPORTS = (
    ("JFK", "New York", "John F. Kennedy International"),
    ("LAX", "Los Angeles", "Los Angeles International"),
    ("ORD", "Chicago", "O'Hare International"),
    ("SFO", "San Francisco", "San Francisco International"),
    ("DFW", "Dallas", "Dallas/Fort Worth International"),
    ("MIA", "Miami", "Miami International"),
)

ROUTES = (
    ("JFK", "LAX", 3983, "AA"),
    ("LAX", "JFK", 3983, "AA"),
    ("JFK", "ORD", 1189, "UA"),
    ("ORD", "JFK", 1189, "UA"),
    ("LAX", "SFO", 543, "UA"),
    ("SFO", "LAX", 543, "UA"),
    ("DFW", "MIA", 1805, "AA"),
    ("MIA", "DFW", 1805, "AA"),
    ("ORD", "SFO", 2963, "UA"),
    ("SFO", "ORD", 2963, "UA"),
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS airports (
    code TEXT PRIMARY KEY,
    city TEXT NOT NULL,
    name TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS flights (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    flight_number TEXT NOT NULL,
    origin TEXT NOT NULL REFERENCES airports(code),
    destination TEXT NOT NULL REFERENCES airports(code),
    departure_at TEXT NOT NULL,
    arrival_at TEXT NOT NULL,
    distance_km INTEGER NOT NULL,
    capacity INTEGER NOT NULL,
    seats_available INTEGER NOT NULL,
    UNIQUE(flight_number, departure_at)
);
CREATE INDEX IF NOT EXISTS idx_flights_search
    ON flights(origin, destination, departure_at);
CREATE TABLE IF NOT EXISTS bookings (
    pnr TEXT PRIMARY KEY,
    flight_id INTEGER NOT NULL REFERENCES flights(id),
    passenger_name TEXT NOT NULL,
    email TEXT NOT NULL,
    passengers INTEGER NOT NULL CHECK(passengers BETWEEN 1 AND 9),
    total_amount REAL NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('CONFIRMED', 'CANCELLED')),
    created_at TEXT NOT NULL
);
"""


def init_db():
    connection = connect()
    try:
        connection.executescript(SCHEMA)
        seed_data(connection)
        connection.commit()
    finally:
        connection.close()


def connect():
    import sqlite3

    connection = sqlite3.connect(current_app.config["DATABASE"], timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def seed_data(connection):
    connection.executemany(
        "INSERT OR IGNORE INTO airports (code, city, name) VALUES (?, ?, ?)",
        AIRPORTS,
    )
    start_date = date.today()
    for route_index, (origin, destination, distance_km, carrier) in enumerate(ROUTES):
        for day_offset in range(21):
            flight_date = start_date + timedelta(days=day_offset)
            for slot, hour in enumerate((9, 17), start=1):
                departure = datetime.combine(flight_date, time(hour, 0))
                duration = max(65, int(distance_km / 13.5))
                arrival = departure + timedelta(minutes=duration)
                flight_number = f"{carrier}{100 + route_index * 10 + slot}"
                connection.execute(
                    """
                    INSERT OR IGNORE INTO flights
                        (flight_number, origin, destination, departure_at, arrival_at,
                         distance_km, capacity, seats_available)
                    VALUES (?, ?, ?, ?, ?, ?, 120, 120)
                    """,
                    (
                        flight_number,
                        origin,
                        destination,
                        departure.isoformat(timespec="minutes"),
                        arrival.isoformat(timespec="minutes"),
                        distance_km,
                    ),
                )

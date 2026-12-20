import json
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

from airline import create_app


class AirlineAppTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        database = str(Path(self.temp_dir.name) / "test.sqlite3")
        self.app = create_app(
            {
                "TESTING": True,
                "DATABASE": database,
                "SECRET_KEY": "test-key",
            }
        )
        self.client = self.app.test_client()
        self.travel_date = (date.today() + timedelta(days=1)).isoformat()

    def tearDown(self):
        self.temp_dir.cleanup()

    def search(self, passengers=1):
        return self.client.get(
            "/api/search",
            query_string={
                "origin": "JFK",
                "destination": "LAX",
                "date": self.travel_date,
                "passengers": passengers,
            },
        )

    def test_home_page_renders_search_form(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'id="search-form"', response.data)

    def test_search_returns_predicted_fares_and_one_recommendation(self):
        response = self.search()
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["count"], 2)
        self.assertTrue(all(flight["predicted_fare"] > 0 for flight in payload["flights"]))
        self.assertEqual(
            sum(flight["is_recommended"] for flight in payload["flights"]), 1
        )

    def test_search_rejects_invalid_passenger_count(self):
        response = self.search(passengers=10)
        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.get_json())

    def test_search_for_today_excludes_departed_flights(self):
        response = self.client.get(
            "/api/search",
            query_string={
                "origin": "JFK",
                "destination": "LAX",
                "date": date.today().isoformat(),
                "passengers": 1,
            },
        )
        self.assertEqual(response.status_code, 200)
        now = datetime.now().isoformat(timespec="minutes")
        for flight in response.get_json()["flights"]:
            self.assertGreaterEqual(flight["departure_at"], now)

    def test_booking_and_cancellation_update_available_seats(self):
        flight = self.search().get_json()["flights"][0]
        original_seats = flight["seats_left"]
        booking = self.client.post(
            "/api/bookings",
            data=json.dumps(
                {
                    "flight_id": flight["id"],
                    "passenger_name": "Alex Student",
                    "email": "alex@example.com",
                    "passengers": 2,
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(booking.status_code, 201)
        booking_data = booking.get_json()
        self.assertEqual(booking_data["status"], "CONFIRMED")
        self.assertEqual(booking_data["passengers"], 2)

        updated = self.search().get_json()["flights"][0]
        self.assertEqual(updated["seats_left"], original_seats - 2)

        lookup = self.client.get(
            "/api/bookings",
            query_string={"pnr": booking_data["pnr"], "email": "alex@example.com"},
        )
        self.assertEqual(lookup.status_code, 200)
        self.assertEqual(lookup.get_json()["status"], "CONFIRMED")

        cancellation = self.client.post(
            f"/api/bookings/{booking_data['pnr']}/cancel",
            json={"email": "alex@example.com"},
        )
        self.assertEqual(cancellation.status_code, 200)
        self.assertEqual(cancellation.get_json()["status"], "CANCELLED")
        self.assertEqual(self.search().get_json()["flights"][0]["seats_left"], original_seats)

    def test_booking_rejects_invalid_email(self):
        flight = self.search().get_json()["flights"][0]
        response = self.client.post(
            "/api/bookings",
            json={
                "flight_id": flight["id"],
                "passenger_name": "Alex Student",
                "email": "not-an-email",
            },
        )
        self.assertEqual(response.status_code, 400)

    def test_booking_cannot_overbook_flight(self):
        flight = self.search().get_json()["flights"][0]
        with self.app.app_context():
            from airline import get_db

            db = get_db()
            db.execute(
                "UPDATE flights SET capacity = 1, seats_available = 1 WHERE id = ?",
                (flight["id"],),
            )
            db.commit()

        response = self.client.post(
            "/api/bookings",
            json={
                "flight_id": flight["id"],
                "passenger_name": "Alex Student",
                "email": "alex@example.com",
                "passengers": 2,
            },
        )
        self.assertEqual(response.status_code, 409)
        remaining = self.search().get_json()["flights"][0]["seats_left"]
        self.assertEqual(remaining, 1)


if __name__ == "__main__":
    unittest.main()

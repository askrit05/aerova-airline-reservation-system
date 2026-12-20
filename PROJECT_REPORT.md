# Airline Reservation System with Smart Fare Estimation

## Abstract

This project is a web-based airline reservation prototype that lets a user search sample flights, compare estimated fares, reserve seats, retrieve a reservation, and cancel it. A machine-learning regression model estimates fares from route and booking context. SQLite stores airports, flight schedules, remaining seats, and reservations. The project demonstrates a full-stack workflow with a Python web framework, a relational database, and a small applied ML component.

## Problem statement

Travellers need a simple way to compare flight options and manage a reservation. The project explores how a reservation workflow can be implemented and how a data-driven estimate can add context to a flight search. It is a learning prototype rather than a real travel service.

## Objectives

- Build a responsive flight search and booking interface.
- Store sample flight and reservation data in a relational database.
- Prevent a booking from reserving more seats than are available.
- Provide a fare estimate based on multiple route and booking features.
- Recommend one flight using fare, duration, and estimated emissions.
- Test successful and invalid booking workflows.

## Scope and user roles

The prototype has one public user flow and no accounts:

1. Search for direct sample flights.
2. Compare the flight details and model-estimated fare.
3. Enter passenger name and email to create a reservation.
4. Use the generated PNR and booking email to look up or cancel it.

The app does not process payments, send email, authenticate users, or connect to live airline systems.

## Tools and technologies

| Tool/technology | Use |
|---|---|
| Python 3.10+ | Application language |
| Flask | Web server and REST-style JSON endpoints |
| SQLite | Local relational storage |
| scikit-learn | Random-forest regression model |
| HTML, CSS, JavaScript | Browser interface |
| VS Code and a web browser | Development and manual demonstration |
| Git (recommended) | Local version history and optional GitHub sharing |

## System architecture

```text
Browser (HTML/CSS/JavaScript)
            |
            | HTTP requests / JSON responses
            v
Flask application (search, booking, lookup, cancellation)
        |                              |
        v                              v
SQLite database             scikit-learn fare estimator
(airports, flights,          (synthetic training examples)
 bookings)
```

## Main modules

- **Flight search:** validates origin, destination, date, and passenger count; returns flights with enough remaining seats.
- **Fare estimation:** predicts a per-traveller estimate using route distance, days to departure, occupancy, departure hour, and weekend indicator.
- **Recommendation:** ranks flights by normalized fare, journey duration, and estimated carbon emissions.
- **Booking:** validates passenger details, reserves seats in a SQLite write transaction, and returns a six-character PNR.
- **Manage booking:** checks PNR and booking email before exposing details; cancellation restores the seats once.

## Database design

- **Airport** (`code` primary key, `city`, `name`) has many flights as an origin or destination.
- **Flight** (`id` primary key, flight number, origin/destination airport foreign keys, departure/arrival, distance, capacity, seats available) can have many bookings.
- **Booking** (`pnr` primary key, flight foreign key, passenger name, email, passenger count, total estimate, status, creation time) belongs to one flight.

Foreign-key constraints and checks enforce valid airport references, passenger counts from 1 to 9, and booking states of `CONFIRMED` or `CANCELLED`.

## Machine-learning method

The app trains a `RandomForestRegressor` using generated examples, making the demo repeatable without downloading a dataset. The feature vector is:

```text
[distance_km, days_before_departure, occupancy, departure_hour, is_weekend]
```

The synthetic labels are generated from a simple fare rule. Booking closer to departure and higher occupancy increase the label; departure-time and weekend adjustments are also included. The trained model approximates this rule for a search result. This illustrates supervised regression, feature selection, and prediction, but does not claim real-world accuracy. An extension would replace the synthetic data with a properly licensed, cleaned historical dataset and evaluate the model on a held-out test set.

For recommendations, the implementation computes:

```text
score = 0.55 * normalized_fare
      + 0.30 * normalized_duration
      + 0.15 * normalized_emissions
```

The lowest-scoring available flight is the recommended option. These are illustrative weights, not a universal definition of the best flight.

## Test plan

Automated tests use a temporary SQLite database to verify:

- Search returns sample flights, positive ML fare estimates, and one recommendation.
- Invalid passenger counts are rejected.
- A valid booking creates a reservation and reduces available seats.
- A valid cancellation updates the booking and restores the seats.
- Invalid email input is rejected.
- A booking that exceeds remaining seats returns a conflict and does not change inventory.

Run them with:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## How to run

From the project directory in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Then open `http://127.0.0.1:5000`. The app creates `instance/airline.sqlite3` and sample records automatically.

## Future enhancements

- Add login, role-based administration, and password reset.
- Add seat selection and a more complete flight/airport dataset.
- Add a payment sandbox and email notifications.
- Train and evaluate the fare model on a suitable real dataset.
- Add model metrics, feature importance, and an explanation of recommendations.
- Add API authentication, deployment configuration, and stronger production security.

## Conclusion

The project combines a reservation workflow with a small machine-learning feature. It provides a practical foundation for studying Flask routing, relational data, input validation, transactional updates, regression, and browser-to-server communication. It must remain a demo unless the missing production controls and integrations are designed and reviewed.

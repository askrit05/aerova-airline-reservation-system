# Aerova Airline Reservation System

A third-year student mini-project: a small airline booking website with a machine-learning fare estimate, flight recommendations, and a SQLite reservation workflow.

> **Academic demo only.** Schedules and prices are synthetic. This app is not connected to an airline, payment processor, or email service. Do not enter real passenger data.

## Features

- Search direct sample flights by airport, date, and passenger count.
- Compare predicted fare, journey time, estimated emissions, and seats remaining.
- Highlight a "Best overall" option using a weighted fare/time/emissions score.
- Reserve seats and receive a six-character booking reference (PNR).
- Find a booking using its PNR and booking email, then cancel it.
- Use a responsive interface without a JavaScript framework or external font dependency.
- Store sample airports, flights, and bookings locally in SQLite.

## Technology

- Python 3.10 or newer
- Flask for the local web server and JSON API
- SQLite for the database (included with Python)
- scikit-learn `RandomForestRegressor` for the fare estimation model
- HTML, CSS, and vanilla JavaScript for the interface
- VS Code and a current browser; Git is recommended for version history

## Run on Windows

Open PowerShell in this project folder:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Open <http://127.0.0.1:5000> in a browser. Stop the local server with **Ctrl+C** in PowerShell.

The database is created automatically at `instance/airline.sqlite3` on first run. Sample schedules cover six US airports and 21 days beginning today. The database is local and is excluded from Git.

## Windows executable

The Windows one-file build can be started by double-clicking `Aerova_Airline_Reservation_System.exe`; it opens the browser at `http://127.0.0.1:5000`. The launcher binds to `127.0.0.1` only, so it is for the computer running the executable, not other computers on a network. Each Windows user stores their own demo database in `%LOCALAPPDATA%\AerovaDemo`.

To rebuild the executable from source on Windows, install Python 3.10+ and run:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\build_exe.ps1
```

The executable is written into the parent `Shivendra_Projects` folder and is separate from the source ZIP. Share the EXE for a no-Python local demo; share the ZIP as well if recipients need to inspect/edit the source. Have recipients copy the EXE to a local folder before running. An unsigned build may trigger a Windows security warning; do not disable antivirus. A shared folder distributes the app; it does not make `127.0.0.1` or one user's reservations accessible to other PCs. A multi-user network service would need a separately hosted server, authentication, and security review.

## Run the tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The tests use a temporary database and cover flight search, the recommendation and fare fields, validation, successful booking/cancellation, and overbooking protection.

## How the ML feature works

`airline/ml.py` trains a small random-forest regression model from reproducible synthetic examples. Its input features are:

1. Route distance in kilometres
2. Days before departure
3. Current seat occupancy
4. Departure hour
5. Whether the departure is on a weekend

The synthetic target fare uses a transparent rule: fares tend to rise closer to departure and as a flight fills, with small time/weekend effects. The model learns an approximation of those examples and predicts an estimated per-traveller fare. It is an educational ML demonstration, not a production pricing model or a forecast trained on real airline data.

The recommendation score normalizes fare, journey time, and estimated emissions within the current search and combines them with weights of 55%, 30%, and 15%. The lowest score is labelled "Best overall." These weights are easy to discuss and adjust for a class experiment.

## Project layout

```text
airline-reservation-system/
  airline/
    __init__.py       Flask app factory, routes, booking workflow
    database.py       SQLite schema and sample data
    ml.py             Fare model training and prediction
  static/
    css/style.css     Responsive visual design
    js/app.js         Search, booking, and manage-booking interactions
  templates/index.html
  tests/test_app.py
  app.py              Local development entry point
  desktop_launcher.py Local-only browser launcher for the packaged app
  build_exe.ps1       Windows PyInstaller build command
  requirements.txt
  requirements-build.txt
  START_HERE.txt     Quick handoff and Windows run instructions
  PROJECT_REPORT.md  Submission-ready project overview
  Aerova_Project_Presentation.pptx
  PRESENTER_NOTES.txt
```

## API overview

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/airports` | List supported airports |
| `GET` | `/api/search?origin=JFK&destination=LAX&date=YYYY-MM-DD&passengers=1` | Search flights |
| `POST` | `/api/bookings` | Reserve seats; JSON: `flight_id`, `passenger_name`, `email`, `passengers` |
| `GET` | `/api/bookings?pnr=ABC123&email=name@example.com` | Look up a booking |
| `POST` | `/api/bookings/ABC123/cancel` | Cancel a booking; JSON: `email` |

## Local folder or GitHub?

Start and test it locally first. Git is useful even if the project stays on one computer because it records changes and makes it easier to recover earlier work. GitHub is optional:

- Keep the repository **private** when sharing with your brother or instructor.
- Make it public only if the course permits it and you have checked that it contains no personal data, credentials, or local database.
- The `.gitignore` excludes the virtual environment, Python cache, and SQLite instance database. Never commit real passenger records or secrets.

From this project folder, Git can be initialized with:

```powershell
git init
git add .
git commit -m "Add airline reservation mini-project"
```

Publishing requires creating a repository in the student's own GitHub account and explicitly adding that repository as a remote. The project is not published automatically.

For sharing with another student, send the clean project ZIP together with (or containing) the presentation. `START_HERE.txt` is the quick Windows setup guide; `PRESENTER_NOTES.txt` is an optional talk track. The ZIP should not include `.venv`, `instance/airline.sqlite3`, or Python cache files; each student creates their own environment and sample database locally.

## Important limitations

- Authentication, payment, email notifications, seat maps, and live airline/GDS connections are intentionally not implemented.
- The demo uses a single shared sample seat inventory, not production-grade inventory locking across multiple servers.
- Before any deployment, replace the development secret, add authentication and security review, use real operational controls, and comply with privacy/payment regulations.
- For a class submission, the student should run the app, understand the database and model, and adapt the report/design to match their own work and course requirements.

import os
import socket
import threading
import time
import webbrowser
from pathlib import Path

from airline import create_app

HOST = "127.0.0.1"
PORT = 5000
URL = f"http://{HOST}:{PORT}"


def main():
    data_root = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "AerovaDemo"
    data_root.mkdir(parents=True, exist_ok=True)
    database = data_root / "airline.sqlite3"

    with socket.socket() as probe:
        try:
            probe.bind((HOST, PORT))
        except OSError:
            print(f"Port {PORT} is already in use. Close the other app and try again.")
            input("Press Enter to close this window.")
            return

    app = create_app(
        {
            "DATABASE": str(database),
            "SECRET_KEY": "local-aerova-demo",
        }
    )
    print(f"Aerova is running at {URL}")
    print("This demo is available only on this computer. Press Ctrl+C to stop.")

    def open_browser():
        time.sleep(1.0)
        webbrowser.open(URL)

    threading.Thread(target=open_browser, daemon=True).start()
    app.run(host=HOST, port=PORT, debug=False, use_reloader=False, threaded=True)


if __name__ == "__main__":
    main()

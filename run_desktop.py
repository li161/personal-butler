from __future__ import annotations

import os
import socket
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))


def wait_for_server(host: str, port: int, timeout: float = 30.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection((host, port), timeout=0.5):
                return True
        except OSError:
            time.sleep(0.25)
    return False


def main() -> int:
    try:
        import uvicorn
        import webview
    except ImportError as exc:
        print(f"Missing desktop dependencies: {exc}")
        print("Run the platform setup script first.")
        return 1

    os.environ.setdefault("BUTLER_RUNTIME", "mock")
    os.environ.setdefault("BUTLER_HOST", "127.0.0.1")
    os.environ.setdefault("BUTLER_PORT", "8765")

    host = os.environ["BUTLER_HOST"]
    port = int(os.environ["BUTLER_PORT"])
    config = uvicorn.Config(
        "app.main:app",
        host=host,
        port=port,
        log_level="info",
        reload=False,
    )
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True, name="butler-api")
    thread.start()

    if not wait_for_server(host, port):
        print("Personal Butler backend did not start. Check the error output above.")
        server.should_exit = True
        return 1

    window = webview.create_window(
        "Personal Butler",
        f"http://{host}:{port}",
        width=1240,
        height=820,
        min_size=(760, 560),
        background_color="#10131a",
    )
    try:
        webview.start()
    finally:
        server.should_exit = True
        thread.join(timeout=5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

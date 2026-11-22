"""A scripted CoinMarketCap stand-in on 127.0.0.1 for client tests (standard library HTTP server, no network)."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from aktuari import config

FAKE_KEY = "fixture-only-placeholder-not-a-credential"


def envelope(data, *, credit_count=1, error_code=0, error_message=None) -> dict:
    return {
        "status": {
            "timestamp": "2026-11-22T00:00:00.000Z",
            "error_code": error_code,
            "error_message": error_message,
            "elapsed": 1,
            "credit_count": credit_count,
        },
        "data": data,
    }


class FakeCMC:
    """Serves `script` replies in order (status, payload dict, extra headers); repeats the last one when exhausted."""

    def __init__(self, script: list[tuple[int, dict, dict]]):
        self.script = list(script)
        self.requests: list[dict] = []
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802 (http.server API)
                fake.requests.append({"path": self.path, "headers": {k.lower(): v for k, v in self.headers.items()}})
                status, payload, headers = fake.script.pop(0) if len(fake.script) > 1 else fake.script[0]
                body = json.dumps(payload).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                for name, value in headers.items():
                    self.send_header(name, value)
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)

    def __enter__(self) -> FakeCMC:
        self.thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self.server.shutdown()
        self.server.server_close()


def fake_config(base_url: str) -> dict:
    """The real config with both base URLs pointed at the fake server and short, deterministic pacing."""
    cfg = config.load()
    cfg["api"]["base_url"] = base_url
    cfg["api"]["keyless_base_url"] = base_url + "/public-api"
    cfg["api"]["timeout_seconds"] = 5
    return cfg


class FakeClock:
    """Monotonic clock that only moves when the client sleeps; records every sleep."""

    def __init__(self):
        self.now = 1000.0
        self.sleeps: list[float] = []

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds

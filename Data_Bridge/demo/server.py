"""Local receiving demo for bridge.py; no third-party dependencies."""

import json
import math
import os
import threading
from collections import deque
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

MAX_SAMPLES = 200
MAX_BODY_BYTES = 1024 * 1024
PAGE = Path(__file__).with_name("index.html")


def finite_number(value):
    return type(value) in (int, float) and math.isfinite(value)


def validate_sample(sample):
    if not isinstance(sample, dict) or set(sample) != {"captured_at", "position", "matrix"}:
        raise ValueError("Expected captured_at, position and matrix only")
    timestamp = sample["captured_at"]
    if not isinstance(timestamp, str):
        raise ValueError("captured_at must be an ISO 8601 timestamp with timezone")
    try:
        parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    except ValueError:
        raise ValueError("captured_at must be an ISO 8601 timestamp with timezone") from None
    if parsed.tzinfo is None:
        raise ValueError("captured_at must include a timezone")
    position = sample["position"]
    if not isinstance(position, dict) or set(position) != {"x", "y", "z"}:
        raise ValueError("position must contain x, y and z")
    if any(value is not None and not finite_number(value) for value in position.values()):
        raise ValueError("Coordinates must be finite numbers or null")
    matrix = sample["matrix"]
    if (not isinstance(matrix, list) or len(matrix) != 24
            or any(not isinstance(row, list) or len(row) != 32
                   or any(not finite_number(value) for value in row) for row in matrix)):
        raise ValueError("matrix must contain 24 rows of 32 finite numbers")


class DemoServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address):
        super().__init__(address, Handler)
        self.samples = deque(maxlen=MAX_SAMPLES)
        self.total = 0
        self.lock = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(10)

    def send_body(self, status, body, content_type="application/json; charset=utf-8"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, status, value):
        self.send_body(status, json.dumps(value, allow_nan=False).encode("utf-8"))

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == "/":
            self.send_body(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        elif url.path == "/api/samples":
            try:
                after = int(parse_qs(url.query).get("after", ["0"])[0])
                if after < 0:
                    raise ValueError()
            except ValueError:
                self.send_json(400, {"error": "after must be a non-negative integer"})
                return
            with self.server.lock:
                result = {
                    "total": self.server.total,
                    "capacity": MAX_SAMPLES,
                    "samples": [item for item in self.server.samples if item["id"] > after],
                }
            self.send_json(200, result)
        else:
            self.send_json(404, {"error": "Not found"})

    def do_POST(self):
        if urlsplit(self.path).path not in ("/", "/api/samples"):
            self.send_json(404, {"error": "Not found"})
            return
        if self.headers.get_content_type() != "application/json":
            self.send_json(415, {"error": "Use Content-Type: application/json"})
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_json(400, {"error": "Invalid Content-Length"})
            return
        if not 0 < size <= MAX_BODY_BYTES:
            self.send_json(413, {"error": "Body must be between 1 byte and 1 MiB"})
            return
        try:
            sample = json.loads(self.rfile.read(size))
            validate_sample(sample)
        except (ValueError, OverflowError, RecursionError) as error:
            self.send_json(400, {"error": str(error)})
            return
        with self.server.lock:
            self.server.total += 1
            sample_id = self.server.total
            self.server.samples.append({
                "id": sample_id,
                "received_at": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                "data": sample,
            })
        self.send_json(201, {"received": True, "id": sample_id})

    def log_message(self, format, *args):
        # Polling is frequent; print POSTs and errors only.
        if self.command != "GET" or (len(args) > 1 and str(args[1]) != "200"):
            super().log_message(format, *args)


def main():
    port = int(os.environ.get("API_PORT", "4000"))
    with DemoServer(("127.0.0.1", port)) as server:
        print(f"Receiving demo: http://127.0.0.1:{server.server_port}/", flush=True)
        print("Accepts bridge POSTs at /; press Ctrl+C to stop.", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nDemo stopped.", flush=True)


if __name__ == "__main__":
    main()

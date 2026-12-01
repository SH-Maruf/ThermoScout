"""Standalone ESP32-to-API bridge. Uses only the Python standard library."""

import json
import math
import os
import queue
import threading
import time
import urllib.request
from datetime import datetime, timezone


def positive_seconds(value):
    seconds = float(value)
    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError("SEND_INTERVAL_SECONDS must be finite and greater than zero")
    return seconds


def read_position():
    """Replace this function with a live position source when available."""
    position = {}
    for axis in ("x", "y", "z"):
        value = os.environ.get(f"POSITION_{axis.upper()}")
        position[axis] = float(value) if value else None
        if position[axis] is not None and not math.isfinite(position[axis]):
            raise ValueError(f"POSITION_{axis.upper()} must be finite")
    return position


def fetch_sample(source_url, position_provider=read_position):
    with urllib.request.urlopen(source_url, timeout=1.5) as response:
        values = [float(value) for value in response.read().decode("utf-8").split(",")]
    # The current ESP32 endpoint has no sensor acquisition timestamp.
    received_at = datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    if len(values) != 24 * 32 or not all(math.isfinite(value) for value in values):
        raise ValueError("Expected 768 finite temperature values from ESP32")
    return {
        "captured_at": received_at,
        "position": position_provider(),
        "matrix": [values[offset:offset + 32] for offset in range(0, len(values), 32)],
    }


class ApiSender:
    """Upload in the background; retain only the latest pending sample."""

    def __init__(self, api_url):
        self.api_url = api_url
        self.pending = queue.Queue(maxsize=1)
        self.stopped = threading.Event()
        self.worker = threading.Thread(target=self._run, daemon=True)
        self.worker.start()

    def submit(self, sample):
        # Serialize now so later caller changes cannot alter the queued sample.
        body = json.dumps(sample, allow_nan=False).encode("utf-8")
        try:
            self.pending.put_nowait(body)
        except queue.Full:
            try:
                self.pending.get_nowait()
            except queue.Empty:
                pass
            self.pending.put_nowait(body)

    def _run(self):
        while not self.stopped.is_set():
            try:
                body = self.pending.get(timeout=0.2)
            except queue.Empty:
                continue
            if self.stopped.is_set():
                break
            request = urllib.request.Request(
                self.api_url,
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(request, timeout=5) as response:
                    if not 200 <= response.status < 300:
                        raise RuntimeError(f"API returned HTTP {response.status}")
            except Exception as error:
                print(f"API upload failed (sample dropped): {error}", flush=True)

    def close(self):
        self.stopped.set()
        self.worker.join(timeout=6)


def main():
    port = int(os.environ.get("API_PORT", "4000"))
    if not 1 <= port <= 65535:
        raise ValueError("API_PORT must be between 1 and 65535")
    interval = positive_seconds(os.environ.get("SEND_INTERVAL_SECONDS", "0.5"))
    api_url = os.environ.get("API_URL", f"http://127.0.0.1:{port}/")
    source_url = os.environ.get("ESP32_URL", "http://192.168.4.1/matrix")
    read_position()  # Validate configured coordinates before starting.
    sender = ApiSender(api_url)
    print(f"Reading {source_url}; posting to {api_url} every {interval}s", flush=True)
    print("captured_at uses receiver time until sensor timestamps are available.", flush=True)
    next_sample = time.monotonic()
    try:
        while True:
            time.sleep(max(0, next_sample - time.monotonic()))
            try:
                sender.submit(fetch_sample(source_url))
            except Exception as error:
                print(f"Sample skipped: {error}", flush=True)
            next_sample += interval
            # Skip missed slots instead of sending a burst after a slow fetch.
            now = time.monotonic()
            if next_sample < now:
                next_sample += (math.floor((now - next_sample) / interval) + 1) * interval
    except KeyboardInterrupt:
        print("\nStopping bridge.", flush=True)
    finally:
        sender.close()


if __name__ == "__main__":
    main()

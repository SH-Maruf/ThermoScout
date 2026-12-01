# API Receiver Demo

A standalone local receiver using only the Python standard library. It provides an HTTP API and a scrollable web list, without modifying or depending on the existing Receiver, UI, or firmware.

## Getting started

Open a terminal at the project root and start the receiver:

```sh
API_PORT=4000 python3 Data_Bridge/demo/server.py
```

Open **http://127.0.0.1:4000/** in your browser.

Start the existing bridge in a second terminal (requires connectivity to the ESP32):

```sh
API_PORT=4000 SEND_INTERVAL_SECONDS=0.5 python3 Data_Bridge/bridge.py
```

Use the same `API_PORT` for the demo and the bridge. If `API_URL` is set, make sure it points to the demo, for example `http://127.0.0.1:4000/`.

Each received sample displays its ID, `captured_at`, XYZ coordinates, temperature range, and reception time. Expand "View full JSON" to read the entire 24 × 32 matrix. Uncheck "Follow latest samples" to scroll through older records while new samples continue to arrive.

## Try it without hardware

The demo does not insert simulated data automatically. After starting the receiver, send a sample manually from another terminal:

```sh
python3 - <<'PY'
import json
import urllib.request
from datetime import datetime, timezone

sample = {
    "captured_at": datetime.now(timezone.utc).isoformat(),
    "position": {"x": 1.2, "y": 3.4, "z": 2.0},
    "matrix": [[round(23 + row * 0.1 + col * 0.02, 2)
                for col in range(32)] for row in range(24)],
}
request = urllib.request.Request(
    "http://127.0.0.1:4000/",
    data=json.dumps(sample).encode(),
    headers={"Content-Type": "application/json"},
    method="POST",
)
with urllib.request.urlopen(request) as response:
    print(response.read().decode())
PY
```

## API and storage

- `POST /` or `POST /api/samples`: accepts the three-field bridge JSON and returns `201 {"received": true, "id": 1}` on success.
- `GET /api/samples?after=0`: returns retained samples after the specified ID, together with the total received count.
- Validates a timestamp with a timezone, XYZ coordinates (numbers or `null`), and a 24 × 32 matrix of finite numbers. Invalid payloads return 400 and are not added to the list.
- Keeps only the latest 200 samples in memory. Records are not persisted and reset on restart. The page polls every 0.5 seconds; closing it does not stop the server from receiving data.
- Binds only to `127.0.0.1` for use by the bridge and browser on the same computer. This demo illustrates data reception.

Press `Ctrl+C` to stop the receiver.

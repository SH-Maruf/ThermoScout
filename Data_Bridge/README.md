# Data Bridge

A standalone Python component using only the standard library. It reads the ESP32 `/matrix` endpoint and POSTs the raw 24 × 32 temperature matrix to an HTTP API. The existing Receiver, UI, and firmware do not need to be started or modified.

Run from the project root:

```sh
API_PORT=4000 SEND_INTERVAL_SECONDS=0.5 python3 Data_Bridge/bridge.py
```

The default destination is `http://127.0.0.1:4000/`. This is the receiving port of the receiving service; the bridge itself does not start an HTTP server. The receiving service must accept JSON POST requests and return HTTP 2xx.

| Environment variable | Default | Purpose |
| --- | --- | --- |
| `API_PORT` | `4000` | Local receiving service port |
| `SEND_INTERVAL_SECONDS` | `0.5` | Sample interval in seconds; must be greater than zero |
| `ESP32_URL` | `http://192.168.4.1/matrix` | Matrix source |
| `API_URL` | Unset | Overrides the full destination, including host, port, and path |
| `POSITION_X`, `POSITION_Y`, `POSITION_Z` | Unset | Optional fixed coordinates; unset axes are sent as `null` |

Example with a fixed position:

```sh
POSITION_X=1.2 POSITION_Y=3.4 POSITION_Z=2.0 \
API_PORT=4000 SEND_INTERVAL_SECONDS=0.5 python3 Data_Bridge/bridge.py
```

Each request contains only these three fields (the actual matrix has 24 rows of 32 values):

```json
{
  "captured_at": "2026-12-01T15:30:00.123Z",
  "position": {"x": 1.2, "y": 3.4, "z": 2.0},
  "matrix": [[23.1, 23.4, 24.0], [23.2, 23.5, 24.1]]
}
```

The current ESP32 response does not include a sensor acquisition timestamp or position, so `captured_at` currently represents the UTC time when the computer receives the matrix. Connect a live position source through `read_position()`; fixed environment variables do not track movement.

Uploads run in the background. If the API is slow, only the latest pending sample is retained, replacing older pending samples. Failed requests print an error and are dropped; sampling continues on the next cycle. This bridge forwards live samples and does not guarantee storage or retries for every record. If fetching takes longer than the interval, missed slots are skipped without a catch-up burst. The computer must be able to reach both the ESP32 and the receiving service.

Press `Ctrl+C` to stop.

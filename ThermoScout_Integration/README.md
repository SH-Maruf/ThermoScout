# ThermoScout – Thermal Anomaly Detection with GPS

## Setup
Python 3.12 is recommended. Extract this ZIP and open a terminal in the ThermoScout_Integration folder (the folder containing server.py).
Install dependencies while connected to the internet:

```powershell
python -m pip install -r requirements.txt
```

## Simulation
```powershell
python server.py --mode simulation
```

## Real hardware test
Connect the computer to the ESP32 camera Wi-Fi, then run:

```powershell
python server.py --mode real
```

Open http://127.0.0.1:5000 in a browser. Keep the dashboard open to trigger thermal frame processing.
Stop the server with Ctrl+C before switching modes.

## Troubleshooting
- Thermal data: http://192.168.4.1/matrix (768 comma-separated temperatures).
- GPS and battery: http://192.168.4.1/gps (latitude,longitude,battery).
- Server GPS status: http://127.0.0.1:5000/api/gps
- The GPS endpoint requires compatible ESP32 firmware and a valid GPS fix. Try outdoors if the GPS is unavailable.
- Altitude is not provided by the current endpoint. GPS coordinates represent the drone location, not the exact hotspot location.
- Simulation coordinates and battery values are not real measurements.

## Hardware test checklist
- Confirm real thermal data and valid GPS coordinates and battery percentage.
- Test a normal scene and one or more warm objects against cooler surroundings.
- Check bounding boxes, local temperature differences, and normal-frame filtering.
- Check whether thermal detection continues when GPS is unavailable.
- Report errors, delays, screenshots, and any unexpected detections.

No separate GPS or AI program is required. Actual hardware testing is still pending.

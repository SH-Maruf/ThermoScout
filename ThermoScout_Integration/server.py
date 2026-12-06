from datetime import datetime, timezone
from flask import Flask, Response, jsonify, request, send_from_directory, session
from pathlib import Path
import argparse
import numpy as np
import os
import secrets
import threading
import time

from core.core import Core
from receiver.Reciever import fetch_thermal_frame
from receiver.gps_receiver import fetch_gps_data
from security.auth import AuthManager, make_auth_decorators
from security.crypto import EncryptedLogStore, ensure_self_signed_cert


# Paths
BASE_DIR = Path(__file__).resolve().parent
UI_DIR = BASE_DIR / "ui"
LOGS_DIR = BASE_DIR / "logs"
CERTS_DIR = BASE_DIR / "certs"
LOGS_DIR.mkdir(exist_ok=True)


def _load_or_create_flask_secret() -> str:
    secret_file = LOGS_DIR / ".flask_secret"
    if secret_file.exists():
        return secret_file.read_text(encoding="utf-8").strip()
    token = secrets.token_hex(32)
    secret_file.write_text(token, encoding="utf-8")
    try:
        os.chmod(secret_file, 0o600)
    except OSError:
        pass
    return token


# Initialize Flask, Core, and Security subsystems
app = Flask(__name__, static_folder=None)
app.secret_key = _load_or_create_flask_secret()
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

core = Core()
auth_manager = AuthManager()
anomaly_store = EncryptedLogStore(LOGS_DIR / ".secret.key", LOGS_DIR / "anomalies.enc")
audit_store = EncryptedLogStore(LOGS_DIR / ".secret.key", LOGS_DIR / "audit.enc")

MODE = "simulation"
AUTH_ENABLED = True
HTTPS_ENABLED = False

GPS_UPDATE_INTERVAL = 1.0
GPS_MAX_AGE = 3.0
ANOMALY_LOG_COOLDOWN = 2.0
last_anomaly_log_time = 0.0

login_required, admin_required = make_auth_decorators(lambda: AUTH_ENABLED)


# GPS data storage
latest_gps = {
    "latitude": None,
    "longitude": None,
    "battery": None,
    "gps_valid": False,
    "timestamp": None,
}
gps_lock = threading.Lock()


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def record_audit(event: str, username: str, role: str | None, outcome: str):
    audit_store.append(
        {
            "timestamp": utc_now_iso(),
            "event": event,
            "username": username,
            "role": role,
            "outcome": outcome,
            "ip": request.remote_addr or "127.0.0.1",
        }
    )


# Receive GPS data independently
def gps_worker():
    global latest_gps
    while True:
        gps_data = fetch_gps_data()
        with gps_lock:
            latest_gps = gps_data
        time.sleep(GPS_UPDATE_INTERVAL)


# Get the latest GPS data
def get_gps_data():
    if MODE == "simulation":
        return {
            "latitude": 45.4215000,
            "longitude": -75.6972000,
            "battery": 88,
            "gps_valid": True,
            "timestamp": time.time(),
            "simulated": True,
        }

    with gps_lock:
        gps = latest_gps.copy()

    timestamp = gps.get("timestamp")
    if (
        timestamp is None
        or time.time() - timestamp > GPS_MAX_AGE
        or not gps.get("gps_valid")
    ):
        gps = {
            "latitude": None,
            "longitude": None,
            "battery": None,
            "gps_valid": False,
            "timestamp": None,
        }

    gps["simulated"] = False
    return gps


# Authentication routes
@app.route("/login")
def login_page():
    if not AUTH_ENABLED or "user" in session:
        return send_from_directory(UI_DIR, "login.html") if "user" not in session else (
            app.redirect("/")
        )
    return send_from_directory(UI_DIR, "login.html")


@app.route("/api/login", methods=["POST"])
def api_login():
    data = request.get_json(silent=True) or {}
    username = data.get("username", "")
    password = data.get("password", "")
    client_ip = request.remote_addr or "127.0.0.1"

    ok, payload, status_code = auth_manager.authenticate(username, password, client_ip)
    if not ok:
        event_name = "login_locked" if status_code == 429 else "login_failed"
        record_audit(event_name, username or "unknown", None, "denied")
        return jsonify({"error": payload}), status_code

    session["user"] = payload["username"]
    session["role"] = payload["role"]
    session["display_name"] = payload["display_name"]
    record_audit("login_success", payload["username"], payload["role"], "success")
    return jsonify({"status": "authenticated", "user": payload}), 200


@app.route("/api/logout", methods=["POST"])
def api_logout():
    username = session.get("user", "unknown")
    role = session.get("role")
    session.clear()
    record_audit("logout", username, role, "success")
    return jsonify({"status": "logged_out"}), 200


@app.route("/api/me")
@login_required
def api_me():
    return jsonify(
        {
            "username": session.get("user", "guest"),
            "role": session.get("role", "admin" if not AUTH_ENABLED else "operator"),
            "display_name": session.get("display_name", "Guest"),
            "https": HTTPS_ENABLED,
            "auth_enabled": AUTH_ENABLED,
        }
    )


# Admin-only encrypted vault & CSV export
@app.route("/api/security/logs")
@admin_required
def api_security_logs():
    return jsonify(
        {
            "anomalies": anomaly_store.read_all(limit=50),
            "raw_ciphertext_sample": anomaly_store.read_raw_lines(limit=6),
            "audit_events": audit_store.read_all(limit=50),
        }
    )


@app.route("/api/security/export.csv")
@admin_required
def api_security_export_csv():
    record_audit(
        "export_csv",
        session.get("user", "admin"),
        session.get("role", "admin"),
        "success",
    )
    csv_text = anomaly_store.export_csv()
    return Response(
        csv_text,
        mimetype="text/csv",
        headers={
            "Content-Disposition": "attachment; filename=thermoscout_anomalies.csv"
        },
    )


# Load the original UI with bridge + security bar injected
@app.route("/")
@login_required
def index():
    html = (UI_DIR / "index.html").read_text(encoding="utf-8")
    html = html.replace(
        "</body>",
        '<script src="/ui_bridge.js"></script><script src="/security_panel.js"></script></body>',
    )
    return html


# Serve protected UI assets
@app.route("/<path:filename>")
@login_required
def ui_files(filename):
    return send_from_directory(UI_DIR, filename)


# Generate simulated thermal data
def generate_simulated_frame():
    frame = np.random.normal(25, 0.3, (24, 32)).astype(np.float32)
    scene_id = core.frame_id // 30
    rng = np.random.default_rng(scene_id)

    if scene_id % 4 == 0:
        return frame

    num_hotspots = rng.integers(0, 9)
    for _ in range(num_hotspots):
        width = rng.integers(3, 7)
        height = rng.integers(3, 7)
        x = rng.integers(0, 32 - width + 1)
        y = rng.integers(0, 24 - height + 1)
        temperature = rng.uniform(35, 100)
        frame[y : y + height, x : x + width] = temperature

    return frame


# Thermal data API
@app.route("/api/frame")
@login_required
def get_frame():
    global last_anomaly_log_time

    if MODE == "real":
        frame = fetch_thermal_frame()
        if frame is None:
            return (
                jsonify(
                    {
                        "mode": MODE,
                        "gps": get_gps_data(),
                        "error": "ESP32 connection failed",
                    }
                ),
                503,
            )
    else:
        frame = generate_simulated_frame()

    gps = get_gps_data()
    frame = np.asarray(frame, dtype=np.float32)

    if frame.shape != (24, 32):
        return (
            jsonify(
                {
                    "mode": MODE,
                    "gps": gps,
                    "error": "Invalid thermal matrix shape",
                }
            ),
            422,
        )

    if not np.isfinite(frame).all():
        return (
            jsonify(
                {
                    "mode": MODE,
                    "gps": gps,
                    "error": "Invalid temperature values",
                }
            ),
            422,
        )

    result = core.process_frame(frame)
    result["mode"] = MODE
    result["gps"] = gps

    if result["detection"]["anomaly"]:
        result["display_frame"] = True
        result["status"] = "anomaly_detected"

        # Persist encrypted anomaly summary at most once every ANOMALY_LOG_COOLDOWN seconds
        now = time.time()
        if now - last_anomaly_log_time >= ANOMALY_LOG_COOLDOWN:
            last_anomaly_log_time = now
            anomalies = result["detection"]["anomalies"]
            anomaly_store.append(
                {
                    "timestamp": utc_now_iso(),
                    "frame_id": result["frame_id"],
                    "mode": MODE,
                    "region_count": len(anomalies),
                    "max_temp_c": round(max(a["max_temp"] for a in anomalies), 1),
                    "max_local_diff_c": round(
                        max(a["max_local_difference"] for a in anomalies), 1
                    ),
                    "background_temp_c": round(
                        result["detection"]["background_temp"], 1
                    ),
                    "latitude": gps.get("latitude"),
                    "longitude": gps.get("longitude"),
                    "battery": gps.get("battery"),
                }
            )
    else:
        result["thermal_data"] = None
        result["display_frame"] = False
        result["status"] = "normal"

    return jsonify(result)


# Independent GPS API
@app.route("/api/gps")
@login_required
def gps_api():
    return jsonify(get_gps_data())


# Start server
if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["simulation", "real"], default="simulation")
    parser.add_argument(
        "--https", action="store_true", help="Serve dashboard over TLS/HTTPS"
    )
    parser.add_argument(
        "--no-auth", action="store_true", help="Disable authentication (testing only)"
    )
    args = parser.parse_args()

    MODE = args.mode
    AUTH_ENABLED = not args.no_auth
    HTTPS_ENABLED = args.https

    ssl_context = None
    scheme = "http"
    if HTTPS_ENABLED:
        app.config["SESSION_COOKIE_SECURE"] = True
        ssl_context = ensure_self_signed_cert(CERTS_DIR)
        scheme = "https"

    print("=" * 55)
    print("ThermoScout Server Started")
    print("Mode:", MODE)
    print("Auth:", "Enabled (PBKDF2-SHA256 + RBAC)" if AUTH_ENABLED else "Disabled")
    print("Encryption at Rest: Fernet AES-128-CBC + HMAC-SHA256")
    print("Transport:", "TLS/HTTPS" if HTTPS_ENABLED else "HTTP")
    print(f"URL: {scheme}://127.0.0.1:5000")
    print("=" * 55)

    if MODE == "real":
        gps_thread = threading.Thread(target=gps_worker, daemon=True)
        gps_thread.start()
        print("Waiting for thermal and GPS data...")
    else:
        print("Generating simulated thermal and GPS data...")

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False,
        threaded=False,
        ssl_context=ssl_context,
    )
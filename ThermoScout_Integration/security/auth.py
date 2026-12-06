import time
from functools import wraps
from flask import jsonify, redirect, request, session
from werkzeug.security import check_password_hash, generate_password_hash

MAX_FAILED_ATTEMPTS = 5
LOCKOUT_SECONDS = 60


class AuthManager:
    """Manages salted PBKDF2-SHA256 credentials, RBAC roles, and brute-force lockout."""

    def __init__(self):
        # Passwords are never stored in plaintext; each hash includes a unique random salt.
        self.users = {
            "admin": {
                "password_hash": generate_password_hash(
                    "ThermoAdmin2026!", method="pbkdf2:sha256"
                ),
                "role": "admin",
                "display_name": "Facility Admin",
            },
            "operator": {
                "password_hash": generate_password_hash(
                    "ThermoOps2026!", method="pbkdf2:sha256"
                ),
                "role": "operator",
                "display_name": "Drone Operator",
            },
        }
        self._failed_attempts: dict[str, int] = {}
        self._locked_until: dict[str, float] = {}

    def _key(self, username: str, client_ip: str) -> str:
        return f"{username.lower()}::{client_ip}"

    def check_lockout(self, username: str, client_ip: str) -> tuple[bool, int]:
        key = self._key(username, client_ip)
        until = self._locked_until.get(key, 0.0)
        remaining = int(until - time.time())
        if remaining > 0:
            return True, remaining
        if key in self._locked_until:
            del self._locked_until[key]
            self._failed_attempts[key] = 0
        return False, 0

    def authenticate(self, username: str, password: str, client_ip: str):
        username = (username or "").strip().lower()
        password = password or ""
        key = self._key(username, client_ip)

        locked, remaining = self.check_lockout(username, client_ip)
        if locked:
            return False, f"Account temporarily locked. Try again in {remaining}s.", 429

        user = self.users.get(username)
        if user and check_password_hash(user["password_hash"], password):
            self._failed_attempts.pop(key, None)
            self._locked_until.pop(key, None)
            return (
                True,
                {
                    "username": username,
                    "role": user["role"],
                    "display_name": user["display_name"],
                },
                200,
            )

        attempts = self._failed_attempts.get(key, 0) + 1
        self._failed_attempts[key] = attempts

        if attempts >= MAX_FAILED_ATTEMPTS:
            self._locked_until[key] = time.time() + LOCKOUT_SECONDS
            return (
                False,
                f"Too many failed attempts. Locked for {LOCKOUT_SECONDS}s.",
                429,
            )

        remaining_tries = MAX_FAILED_ATTEMPTS - attempts
        return (
            False,
            f"Invalid credentials ({remaining_tries} attempts remaining).",
            401,
        )

    def reset_lockouts(self):
        self._failed_attempts.clear()
        self._locked_until.clear()


def make_auth_decorators(auth_enabled_fn):
    def login_required(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not auth_enabled_fn():
                return view(*args, **kwargs)
            if "user" not in session:
                if request.path.startswith("/api/"):
                    return jsonify({"error": "Authentication required"}), 401
                return redirect("/login")
            return view(*args, **kwargs)

        return wrapped

    def admin_required(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not auth_enabled_fn():
                return view(*args, **kwargs)
            if "user" not in session:
                return jsonify({"error": "Authentication required"}), 401
            if session.get("role") != "admin":
                return (
                    jsonify(
                        {
                            "error": "Forbidden: Admin role required to access encrypted logs."
                        }
                    ),
                    403,
                )
            return view(*args, **kwargs)

        return wrapped

    return login_required, admin_required
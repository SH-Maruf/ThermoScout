import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import server
from security.crypto import EncryptedLogStore


def check(name: str, condition: bool):
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {name}")
    if not condition:
        raise AssertionError(f"Failed: {name}")


def run_security_tests():
    server.app.config["TESTING"] = True
    server.AUTH_ENABLED = True
    server.auth_manager.reset_lockouts()
    client = server.app.test_client()

    # Test 1: Unauthenticated API calls are blocked with 401
    r_frame = client.get("/api/frame")
    r_gps = client.get("/api/gps")
    r_root = client.get("/")
    check(
        "Test 1: Unauthenticated /api/frame, /api/gps return 401 and / redirects",
        r_frame.status_code == 401
        and r_gps.status_code == 401
        and r_root.status_code == 302,
    )

    # Test 2: Salted PBKDF2-SHA256 hashes (not plaintext)
    admin_hash = server.auth_manager.users["admin"]["password_hash"]
    check(
        "Test 2: Password stored as salted PBKDF2-SHA256 hash",
        admin_hash.startswith("pbkdf2:sha256:") and "ThermoAdmin2026!" not in admin_hash,
    )

    # Test 3: Operator can view /api/frame but gets 403 on admin logs
    r_login = client.post(
        "/api/login",
        json={"username": "operator", "password": "ThermoOps2026!"},
    )
    r_op_frame = client.get("/api/frame")
    r_op_logs = client.get("/api/security/logs")
    check(
        "Test 3: Operator RBAC allows telemetry (200) and blocks admin vault (403)",
        r_login.status_code == 200
        and r_op_frame.status_code == 200
        and r_op_logs.status_code == 403,
    )
    client.post("/api/logout")

    # Test 4: Admin can access encrypted logs & CSV export
    r_admin = client.post(
        "/api/login",
        json={"username": "admin", "password": "ThermoAdmin2026!"},
    )
    r_logs = client.get("/api/security/logs")
    r_csv = client.get("/api/security/export.csv")
    check(
        "Test 4: Admin accesses decrypted logs (200) and CSV export (200)",
        r_admin.status_code == 200
        and r_logs.status_code == 200
        and r_csv.status_code == 200,
    )
    client.post("/api/logout")

    # Test 5: Brute-force protection locks out after 5 failed attempts
    server.auth_manager.reset_lockouts()
    codes = []
    for _ in range(5):
        r = client.post(
            "/api/login", json={"username": "admin", "password": "wrong-password"}
        )
        codes.append(r.status_code)
    check(
        "Test 5: Brute-force lockout triggers 429 on 5th failed attempt",
        codes[:4] == [401, 401, 401, 401] and codes[4] == 429,
    )
    server.auth_manager.reset_lockouts()

    # Test 6: Fernet AES encryption at rest hides plaintext and detects tampering
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        store = EncryptedLogStore(tmp_path / "k.key", tmp_path / "test.enc")
        store.append({"latitude": 45.4215, "max_temp_c": 88.2})
        raw_disk = (tmp_path / "test.enc").read_text(encoding="utf-8")
        decrypted = store.read_all()

        # Tamper with ciphertext on disk
        (tmp_path / "test.enc").write_text(raw_disk[:-4] + "XXXX\n", encoding="utf-8")
        tampered = store.read_all()

        check(
            "Test 6: Encryption at rest hides plaintext, decrypts cleanly, and flags tampering",
            "45.4215" not in raw_disk
            and decrypted[0]["max_temp_c"] == 88.2
            and "error" in tampered[0],
        )

    print("\nAll 6 security tests PASSED.")


if __name__ == "__main__":
    run_security_tests()
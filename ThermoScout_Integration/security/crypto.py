import csv
import datetime
import io
import ipaddress
import json
import os
import threading
from pathlib import Path

from cryptography import x509
from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID


class EncryptedLogStore:
    """Stores JSON records on disk encrypted with Fernet (AES-128-CBC + HMAC-SHA256)."""

    def __init__(self, key_path: Path, log_path: Path):
        self.key_path = Path(key_path)
        self.log_path = Path(log_path)
        self.lock = threading.Lock()

        self.key_path.parent.mkdir(parents=True, exist_ok=True)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

        self.key = self._load_or_create_key()
        self.fernet = Fernet(self.key)

    def _load_or_create_key(self) -> bytes:
        if self.key_path.exists():
            return self.key_path.read_bytes().strip()
        key = Fernet.generate_key()
        self.key_path.write_bytes(key)
        try:
            os.chmod(self.key_path, 0o600)
        except OSError:
            pass
        return key

    def append(self, record: dict) -> str:
        payload = json.dumps(record, separators=(",", ":")).encode("utf-8")
        token = self.fernet.encrypt(payload).decode("utf-8")
        with self.lock:
            with self.log_path.open("a", encoding="utf-8") as f:
                f.write(token + "\n")
        return token

    def read_all(self, limit: int = 100) -> list[dict]:
        if not self.log_path.exists():
            return []
        records = []
        with self.lock:
            lines = self.log_path.read_text(encoding="utf-8").splitlines()
        for line in lines[-limit:]:
            line = line.strip()
            if not line:
                continue
            try:
                raw = self.fernet.decrypt(line.encode("utf-8"))
                records.append(json.loads(raw.decode("utf-8")))
            except (InvalidToken, json.JSONDecodeError):
                records.append({"error": "Tampered or unreadable log entry"})
        records.reverse()
        return records

    def read_raw_lines(self, limit: int = 8) -> list[str]:
        if not self.log_path.exists():
            return []
        with self.lock:
            lines = [
                ln.strip()
                for ln in self.log_path.read_text(encoding="utf-8").splitlines()
                if ln.strip()
            ]
        return list(reversed(lines[-limit:]))

    def export_csv(self) -> str:
        records = self.read_all(limit=1000)
        output = io.StringIO()
        fieldnames = [
            "timestamp",
            "frame_id",
            "mode",
            "region_count",
            "max_temp_c",
            "max_local_diff_c",
            "background_temp_c",
            "latitude",
            "longitude",
            "battery",
        ]
        writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in records:
            writer.writerow(row)
        return output.getvalue()


def ensure_self_signed_cert(cert_dir: Path) -> tuple[str, str]:
    """Generates a local self-signed RSA-2048 TLS certificate for HTTPS transport."""
    cert_dir = Path(cert_dir)
    cert_dir.mkdir(parents=True, exist_ok=True)
    cert_path = cert_dir / "cert.pem"
    key_path = cert_dir / "key.pem"

    if cert_path.exists() and key_path.exists():
        return str(cert_path), str(key_path)

    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = issuer = x509.Name(
        [
            x509.NameAttribute(NameOID.COUNTRY_NAME, "CA"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "ThermoScout"),
            x509.NameAttribute(NameOID.COMMON_NAME, "localhost"),
        ]
    )

    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(private_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=5))
        .not_valid_after(now + datetime.timedelta(days=365))
        .add_extension(
            x509.SubjectAlternativeName(
                [
                    x509.DNSName("localhost"),
                    x509.IPAddress(ipaddress.IPv4Address("127.0.0.1")),
                ]
            ),
            critical=False,
        )
        .sign(private_key, hashes.SHA256())
    )

    key_path.write_bytes(
        private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    return str(cert_path), str(key_path)
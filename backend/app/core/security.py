"""Security vault: Fernet encryption at rest, PBKDF2 auth, HS256 tokens, SSRF & upload guards."""
from __future__ import annotations

import base64
import hashlib
import hmac
import io
import ipaddress
import json
import os
import secrets
import socket
import threading
import time
import zipfile
from pathlib import Path
from typing import Any, Dict, Iterable, Optional, Tuple
from urllib.parse import urlparse

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import JSON, Text
from sqlalchemy.types import TypeDecorator

from app.core.config import DATA_DIR, settings

_ENC_PREFIX = "enc:v1:"
_JSON_ENC_KEY = "_enc_v1"
_CACHED_FERNET: Optional[Fernet] = None
_CACHED_JWT_SECRET: Optional[bytes] = None

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB strict cap
MAX_ZIP_FILES = 50
MAX_ZIP_UNCOMPRESSED_BYTES = 20 * 1024 * 1024  # 20 MB uncompressed cap

ALLOWED_VERIFICATION_HOSTS = (
    "boards.greenhouse.io",
    "boards-api.greenhouse.io",
    "jobs.lever.co",
    "api.lever.co",
    "jobs.ashbyhq.com",
    "api.ashbyhq.com",
    "jobs.smartrecruiters.com",
    "api.smartrecruiters.com",
    "myworkdayjobs.com",
    "wellfound.com",
    "ycombinator.com",
    "internshala.com",
    "instahyre.com",
    "unstop.com",
    "naukri.com",
    "remotive.com",
    "arbeitnow.com",
    "linkedin.com",
    "hemant2ai.github.io",
    "t-hub.co",
    "nsrcel.org",
    "c-camp.res.in",
    "tie.org",
    "github.com",
)

_RATE_LOCK = threading.Lock()
_RATE_BUCKETS: Dict[str, list[float]] = {}


def _get_vault_key_bytes() -> bytes:
    env_key = (settings.campushire_encryption_key or os.getenv("CAMPUSHIRE_ENCRYPTION_KEY") or "").strip()
    if env_key:
        return env_key.encode("utf-8")

    key_file: Path = DATA_DIR / ".vault.key"
    try:
        if key_file.exists():
            return key_file.read_bytes().strip()
        key_bytes = Fernet.generate_key()
        key_file.write_bytes(key_bytes)
        try:
            os.chmod(key_file, 0o600)
        except Exception:
            pass
        return key_bytes
    except Exception:
        return Fernet.generate_key()


def _get_fernet() -> Fernet:
    global _CACHED_FERNET
    if _CACHED_FERNET is None:
        _CACHED_FERNET = Fernet(_get_vault_key_bytes())
    return _CACHED_FERNET


def _get_jwt_secret() -> bytes:
    global _CACHED_JWT_SECRET
    if _CACHED_JWT_SECRET is not None:
        return _CACHED_JWT_SECRET
    env_secret = (settings.campushire_jwt_secret or os.getenv("CAMPUSHIRE_JWT_SECRET") or "").strip()
    if env_secret:
        _CACHED_JWT_SECRET = hashlib.sha256(env_secret.encode("utf-8")).digest()
    else:
        _CACHED_JWT_SECRET = hashlib.sha256(b"jwt:" + _get_vault_key_bytes()).digest()
    return _CACHED_JWT_SECRET


def encrypt_text(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    text = str(value)
    if text == "" or text.startswith(_ENC_PREFIX):
        return text
    token = _get_fernet().encrypt(text.encode("utf-8")).decode("ascii")
    return f"{_ENC_PREFIX}{token}"


def decrypt_text(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    text = str(value)
    if not text.startswith(_ENC_PREFIX):
        return text
    token = text[len(_ENC_PREFIX):].encode("ascii")
    try:
        return _get_fernet().decrypt(token).decode("utf-8")
    except InvalidToken:
        return "[Encrypted with another key — configure matching CAMPUSHIRE_ENCRYPTION_KEY]"


class EncryptedText(TypeDecorator):
    """Transparently encrypts string columns on DB write and decrypts on DB read."""

    impl = Text
    cache_ok = True

    def process_bind_param(self, value: Optional[str], dialect: Any) -> Optional[str]:
        return encrypt_text(value)

    def process_result_value(self, value: Optional[str], dialect: Any) -> Optional[str]:
        return decrypt_text(value)


class EncryptedJSON(TypeDecorator):
    """Transparently encrypts JSON dict/list payloads inside JSON/JSONB columns."""

    impl = JSON
    cache_ok = True

    def process_bind_param(self, value: Any, dialect: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, dict) and _JSON_ENC_KEY in value:
            return value
        serialized = json.dumps(value, ensure_ascii=False)
        token = encrypt_text(serialized)
        return {_JSON_ENC_KEY: token}

    def process_result_value(self, value: Any, dialect: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, dict) and _JSON_ENC_KEY in value:
            plain = decrypt_text(str(value[_JSON_ENC_KEY]))
            if plain and plain.startswith("[Encrypted with another key"):
                return {}
            try:
                return json.loads(plain or "{}")
            except Exception:
                return {}
        return value


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200_000)
    return f"pbkdf2_sha256$200000${base64.urlsafe_b64encode(salt).decode()}${base64.urlsafe_b64encode(dk).decode()}"


def verify_password(password: str, stored_hash: Optional[str]) -> bool:
    if not stored_hash or "$" not in stored_hash:
        return False
    try:
        algo, iters_str, salt_b64, dk_b64 = stored_hash.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        salt = base64.urlsafe_b64decode(salt_b64.encode("ascii"))
        expected = base64.urlsafe_b64decode(dk_b64.encode("ascii"))
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, int(iters_str))
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(val: str) -> bytes:
    pad = "=" * (-len(val) % 4)
    return base64.urlsafe_b64decode((val + pad).encode("ascii"))


def create_access_token(
    student_id: str,
    email: Optional[str],
    role: str = "student",
    college: Optional[str] = None,
    expires_seconds: int = 24 * 3600,
) -> str:
    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode("utf-8"))
    now = int(time.time())
    payload = _b64url_encode(
        json.dumps(
            {
                "sub": student_id,
                "email": email or "",
                "role": role,
                "college": college or "",
                "iat": now,
                "exp": now + expires_seconds,
            }
        ).encode("utf-8")
    )
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = _b64url_encode(hmac.new(_get_jwt_secret(), signing_input, hashlib.sha256).digest())
    return f"{header}.{payload}.{sig}"


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    try:
        parts = token.strip().split(".")
        if len(parts) != 3:
            return None
        header_b64, payload_b64, sig_b64 = parts
        signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
        expected_sig = _b64url_encode(hmac.new(_get_jwt_secret(), signing_input, hashlib.sha256).digest())
        if not hmac.compare_digest(sig_b64, expected_sig):
            return None
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        return payload if payload.get("sub") else None
    except Exception:
        return None


def _is_unsafe_ip(ip_str: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_str.split("%")[0])
        return bool(
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
        )
    except ValueError:
        return True


def is_known_job_host(host: str, extra_allowed_hosts: Optional[Iterable[str]] = None) -> bool:
    clean = host.lower().strip(".")
    if clean.startswith("www."):
        clean = clean[4:]
    if any(clean == h or clean.endswith("." + h) for h in ALLOWED_VERIFICATION_HOSTS):
        return True
    if extra_allowed_hosts:
        for eh in extra_allowed_hosts:
            eh_clean = (eh or "").lower().strip().lstrip("www.").strip(".")
            if eh_clean and (clean == eh_clean or clean.endswith("." + eh_clean)):
                return True
    return False


def validate_safe_external_url(
    url: str,
    require_known_job_host: bool = False,
    allow_http: bool = False,
    extra_allowed_hosts: Optional[Iterable[str]] = None,
) -> Tuple[bool, str]:
    """Block SSRF against loopback/private/metadata networks and optionally enforce allowed job hosts."""
    try:
        parsed = urlparse((url or "").strip())
    except Exception:
        return False, "Invalid URL syntax."

    allowed_schemes = ("https", "http") if allow_http else ("https",)
    if parsed.scheme.lower() not in allowed_schemes:
        return False, f"Only {', '.join(s.upper() for s in allowed_schemes)} URLs are permitted."

    host = (parsed.hostname or "").lower().strip()
    if not host or host in {"localhost", "metadata.google.internal", "metadata"}:
        return False, "Internal or loopback hosts are blocked."

    if parsed.username or parsed.password:
        return False, "Embedded credentials in URLs are blocked."

    # Check literal IP first
    try:
        ipaddress.ip_address(host)
        if _is_unsafe_ip(host):
            return False, "Direct private/internal IP targets are blocked."
    except ValueError:
        pass

    if require_known_job_host and not is_known_job_host(host, extra_allowed_hosts=extra_allowed_hosts):
        return False, f"Host '{host}' is not on the approved job board or verified employer allowlist."

    # Resolve DNS IPs to stop DNS rebinding / internal IP tricks
    try:
        addr_infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80))
        resolved_ips = {ai[4][0] for ai in addr_infos if ai[4]}
        if not resolved_ips:
            return False, "Hostname could not be resolved safely."
        for ip_s in resolved_ips:
            if _is_unsafe_ip(ip_s):
                return False, f"Resolved IP {ip_s} is inside a private, loopback, or metadata range."
    except OSError:
        # Fail closed when DNS resolution fails for live fetches
        return False, f"Could not resolve hostname '{host}' safely."

    return True, host


def validate_upload_bytes(content: bytes, max_bytes: int = MAX_UPLOAD_BYTES) -> None:
    if not content:
        raise ValueError("Uploaded file is empty.")
    if len(content) > max_bytes:
        raise ValueError(f"Uploaded file exceeds the {max_bytes // (1024 * 1024)} MB security limit.")


def validate_safe_zip_bytes(content: bytes) -> None:
    validate_upload_bytes(content, max_bytes=MAX_UPLOAD_BYTES)
    try:
        with zipfile.ZipFile(io.BytesIO(content), "r") as zf:
            infos = zf.infolist()
            if len(infos) > MAX_ZIP_FILES:
                raise ValueError(f"ZIP archive has too many entries (max {MAX_ZIP_FILES}).")
            total_uncompressed = 0
            for info in infos:
                norm = info.filename.replace("\\", "/")
                if norm.startswith("/") or ".." in norm.split("/"):
                    raise ValueError(f"Unsafe ZIP path detected: {info.filename}")
                total_uncompressed += int(info.file_size or 0)
                if total_uncompressed > MAX_ZIP_UNCOMPRESSED_BYTES:
                    raise ValueError("ZIP archive uncompressed content exceeds 20 MB safety limit.")
    except zipfile.BadZipFile as exc:
        raise ValueError("Uploaded file is not a valid ZIP archive.") from exc


def check_rate_limit(bucket_key: str, max_calls: int = 15, window_seconds: int = 60) -> Tuple[bool, int]:
    now = time.monotonic()
    cutoff = now - window_seconds
    with _RATE_LOCK:
        hits = [t for t in _RATE_BUCKETS.get(bucket_key, []) if t > cutoff]
        if len(hits) >= max_calls:
            _RATE_BUCKETS[bucket_key] = hits
            return False, 0
        hits.append(now)
        _RATE_BUCKETS[bucket_key] = hits
        return True, max_calls - len(hits)


ZERO_AI_TRAINING_POLICY = {
    "no_ai_training": True,
    "inference_only": True,
    "cross_user_isolation": True,
    "dpdp_compliant_consent": True,
    "description": (
        "Your resumes, referral contacts, emails, and applications are encrypted at rest for your authenticated workspace only. "
        "Explicit DPDP consent is recorded at signup, no user data is ever used to train AI models, and browser state lives in ephemeral session storage."
    ),
}

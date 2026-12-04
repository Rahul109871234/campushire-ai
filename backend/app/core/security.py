"""Application-layer field encryption at rest (Fernet AES-128-CBC + HMAC-SHA256) and zero-training privacy posture."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, Optional

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import JSON, Text
from sqlalchemy.types import TypeDecorator

from app.core.config import DATA_DIR, settings

_ENC_PREFIX = "enc:v1:"
_JSON_ENC_KEY = "_enc_v1"
_CACHED_FERNET: Optional[Fernet] = None


def _get_fernet() -> Fernet:
    global _CACHED_FERNET
    if _CACHED_FERNET is not None:
        return _CACHED_FERNET

    env_key = (settings.campushire_encryption_key or os.getenv("CAMPUSHIRE_ENCRYPTION_KEY") or "").strip()
    if env_key:
        _CACHED_FERNET = Fernet(env_key.encode("utf-8"))
        return _CACHED_FERNET

    key_file: Path = DATA_DIR / ".vault.key"
    try:
        if key_file.exists():
            key_bytes = key_file.read_bytes().strip()
        else:
            key_bytes = Fernet.generate_key()
            key_file.write_bytes(key_bytes)
            try:
                os.chmod(key_file, 0o600)
            except Exception:
                pass
        _CACHED_FERNET = Fernet(key_bytes)
    except Exception:
        _CACHED_FERNET = Fernet(Fernet.generate_key())
    return _CACHED_FERNET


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


ZERO_AI_TRAINING_POLICY = {
    "no_ai_training": True,
    "inference_only": True,
    "cross_user_isolation": True,
    "description": (
        "Your resumes, referral contacts, emails, and applications are encrypted at rest for your private workspace only. "
        "No user data is ever used to train or fine-tune AI models, and client browser state lives strictly in ephemeral session storage."
    ),
}

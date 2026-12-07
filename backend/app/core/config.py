"""Application configuration loaded from environment variables."""
from __future__ import annotations

from pathlib import Path
from typing import List
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_name: str = "CampusHire AI"
    api_prefix: str = "/api/v1"
    log_level: str = "INFO"
    campushire_api_key: str = ""
    campushire_encryption_key: str = ""
    campushire_jwt_secret: str = ""

    database_url: str = f"sqlite:///{(DATA_DIR / 'campushire.db').as_posix()}"

    @field_validator("database_url", mode="before")
    @classmethod
    def _fallback_empty_db_url(cls, v: object) -> str:
        if isinstance(v, str) and v.strip():
            raw = v.strip()
            if raw.startswith("sqlite:///./"):
                rel = raw[len("sqlite:///./"):]
                resolved = (BASE_DIR / rel).resolve()
                resolved.parent.mkdir(parents=True, exist_ok=True)
                return f"sqlite:///{resolved.as_posix()}"
            return raw
        return f"sqlite:///{(DATA_DIR / 'campushire.db').as_posix()}"
    redis_url: str = "redis://localhost:6379/0"
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    llm_provider: str = "local_deterministic"
    embedding_provider: str = "local_deterministic"
    embedding_dim: int = 384
    sarvam_api_key: str = ""
    sarvam_model: str = "sarvam-105b-conversations"
    sarvam_api_url: str = "https://api.sarvam.ai/v1/chat/completions"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"
    gemini_api_key: str = ""
    gemini_embedding_model: str = "text-embedding-004"

    # Optional Cloud Search APIs (free tiers available)
    serper_api_key: str = ""
    google_api_key: str = ""
    google_cx: str = ""

    # Optional Read-Only IMAP Email Sync (never sends mail)
    imap_host: str = "imap.gmail.com"
    imap_port: int = 993
    imap_email: str = ""
    imap_app_password: str = ""

    discovery_request_timeout: float = 10.0
    discovery_rate_limit_delay: float = 0.4
    discovery_enable_live_web: bool = True
    user_agent: str = "CampusHireAI-Verifier/1.0 (+https://github.com/iiitdmj/campushire-ai)"

    # Configurable matching weights (Phase 3 ready)
    match_weight_skills: float = 0.30
    match_weight_projects: float = 0.25
    match_weight_role: float = 0.20
    match_weight_eligibility: float = 0.15
    match_weight_location: float = 0.10

    @property
    def cors_origin_list(self) -> List[str]:
        origins = [o.strip().rstrip("/") for o in self.cors_origins.split(",") if o.strip() and o.strip() != "*"]
        return origins or ["http://localhost:3000", "http://127.0.0.1:3000"]


settings = Settings()

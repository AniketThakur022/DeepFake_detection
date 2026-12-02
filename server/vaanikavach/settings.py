"""Runtime settings, read once from environment variables (see deploy/.env.example).

Nothing here has a secret default that is safe for production: `validate()` refuses to
start a production deployment with missing or placeholder secrets.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache


def _bool(name: str, default: bool) -> bool:
    v = os.environ.get(name)
    return default if v is None else v.strip().lower() in ("1", "true", "yes", "on")


def _int(name: str, default: int) -> int:
    return int(os.environ.get(name, default))


def _float(name: str, default: float) -> float:
    return float(os.environ.get(name, default))


@dataclass(frozen=True)
class Settings:
    env: str = field(default_factory=lambda: os.environ.get("VK_ENV", "development"))          # development | production
    database_url: str = field(default_factory=lambda: os.environ.get("VK_DATABASE_URL", "sqlite:///./vaanikavach.db"))
    redis_url: str = field(default_factory=lambda: os.environ.get("VK_REDIS_URL", ""))        # empty = in-process bus
    # secrets
    admin_api_key: str = field(default_factory=lambda: os.environ.get("VK_ADMIN_API_KEY", ""))  # bootstraps the first tenant
    data_key: str = field(default_factory=lambda: os.environ.get("VK_DATA_KEY", ""))            # Fernet key for voiceprints
    registration_code: str = field(default_factory=lambda: os.environ.get("VK_REGISTRATION_CODE", ""))  # "" = open sign-up
    # web
    cors_origins: tuple[str, ...] = field(default_factory=lambda: tuple(
        o.strip() for o in os.environ.get("VK_CORS_ORIGINS", "").split(",") if o.strip()))
    # limits
    max_upload_mb: float = field(default_factory=lambda: _float("VK_MAX_UPLOAD_MB", 15.0))
    max_audio_seconds: float = field(default_factory=lambda: _float("VK_MAX_AUDIO_SECONDS", 180.0))
    max_concurrent_analyses: int = field(default_factory=lambda: _int("VK_MAX_CONCURRENT_ANALYSES", 2))
    rate_per_minute: int = field(default_factory=lambda: _int("VK_RATE_PER_MINUTE", 60))            # per key / device
    register_per_hour: int = field(default_factory=lambda: _int("VK_REGISTER_PER_HOUR", 20))        # per IP
    max_contacts: int = field(default_factory=lambda: _int("VK_MAX_CONTACTS", 25))
    # features
    enable_asr: bool = field(default_factory=lambda: _bool("VK_ENABLE_ASR", True))
    enable_demo: bool = field(default_factory=lambda: _bool("VK_ENABLE_DEMO", True))             # simulated phones in the console
    preload_models: bool = field(default_factory=lambda: _bool("VK_PRELOAD_MODELS", False))
    # privacy
    event_retention_days: int = field(default_factory=lambda: _int("VK_EVENT_RETENTION_DAYS", 30))
    handshake_ttl_s: int = field(default_factory=lambda: _int("VK_HANDSHAKE_TTL_S", 120))
    pairing_code_ttl_s: int = field(default_factory=lambda: _int("VK_PAIRING_CODE_TTL_S", 600))

    @property
    def production(self) -> bool:
        return self.env == "production"

    def validate(self) -> list[str]:
        """Problems that must stop a production start. Empty list = fine."""
        problems = []
        if self.production:
            if len(self.admin_api_key) < 24 or "change" in self.admin_api_key.lower():
                problems.append("VK_ADMIN_API_KEY must be set to a random value of at least 24 characters")
            if not self.data_key:
                problems.append("VK_DATA_KEY must be set (generate one with: python -m vaanikavach.admin gen-data-key)")
            if self.database_url.startswith("sqlite"):
                problems.append("VK_DATABASE_URL must point to PostgreSQL in production")
            if "*" in self.cors_origins:
                problems.append("VK_CORS_ORIGINS must list explicit origins in production")
        return problems


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()

"""Application configuration loaded from environment variables."""

from __future__ import annotations

import secrets
from enum import StrEnum
from functools import lru_cache

from pydantic import Field, ValidationInfo, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Env(StrEnum):
    LOCAL = "local"
    STAGING = "staging"
    PRODUCTION = "production"


_PRODUCTION_SECRET_MIN_LEN = 32


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    database_url: str = "sqlite:///./misrepresentantes.db"
    app_secret: str = Field(min_length=1, default="local-secret-not-safe")
    env: Env = Env.LOCAL
    rate_limit_per_minute: int = Field(default=30, ge=1)
    # Header carrying the client IP, set by the platform's edge proxy (Railway:
    # "X-Real-IP", which it overwrites on every request). Empty: use the socket
    # peer. Never point this at X-Forwarded-For on Railway: the edge passes the
    # client's own value through, so it can be spoofed.
    client_ip_header: str = ""

    @field_validator("app_secret", mode="after")
    @classmethod
    def _enforce_strong_secret(cls, value: str, info: ValidationInfo) -> str:
        env = info.data.get("env")
        if env in (Env.STAGING, Env.PRODUCTION) and len(value) < _PRODUCTION_SECRET_MIN_LEN:
            raise ValueError(
                f"APP_SECRET must be at least {_PRODUCTION_SECRET_MIN_LEN} characters in {env}"
            )
        return value


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


def generate_secret() -> str:
    return secrets.token_urlsafe(32)

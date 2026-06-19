"""Application configuration loaded from environment variables."""
from __future__ import annotations

from enum import Enum
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Env(str, Enum):
    LOCAL = "local"
    STAGING = "staging"
    PRODUCTION = "production"


class SeedSource(str, Enum):
    DUMMY = "dummy"
    SERVEL = "servel"


class RunSeed(str, Enum):
    TRUE = "true"
    FALSE = "false"
    FORCE = "force"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    db_host: str = "db"
    db_port: int = 3306
    db_user: str = "app"
    db_password: str = "apppw"
    db_name: str = "misrepresentantes"

    app_secret: str = Field(min_length=1)
    env: Env = Env.LOCAL

    run_seed: RunSeed = RunSeed.TRUE
    seed_source: SeedSource = SeedSource.DUMMY

    @property
    def database_url(self) -> str:
        return (
            f"mysql+pymysql://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}?charset=utf8mb4"
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]

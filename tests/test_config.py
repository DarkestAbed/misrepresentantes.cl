"""Config tests — Settings is a pydantic-settings BaseSettings reading env vars.

These tests isolate themselves from conftest's test env with monkeypatch.
"""

import pytest

from app.config import Env, RunSeed, SeedSource, Settings, get_settings


@pytest.fixture
def clean_env(monkeypatch):
    for var in ("RUN_SEED", "SEED_SOURCE", "APP_SECRET", "DB_HOST", "DB_PORT",
                "DB_USER", "DB_PASSWORD", "DB_NAME", "ENV"):
        monkeypatch.delenv(var, raising=False)


def test_settings_defaults(clean_env):
    s = Settings(_env_file=None, app_secret="x")  # type: ignore[call-arg]
    assert s.env == Env.LOCAL
    assert s.run_seed == RunSeed.TRUE
    assert s.seed_source == SeedSource.DUMMY
    assert s.database_url.startswith("mysql+pymysql://")


def test_settings_database_url_format(clean_env):
    s = Settings(  # type: ignore[call-arg]
        _env_file=None,
        app_secret="x",
        db_host="h",
        db_port=3306,
        db_user="u",
        db_password="p",
        db_name="d",
    )
    assert s.database_url == "mysql+pymysql://u:p@h:3306/d?charset=utf8mb4"


def test_get_settings_is_cached():
    a = get_settings()
    b = get_settings()
    assert a is b

"""Pytest fixtures and helpers."""

from __future__ import annotations

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, pool
from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel

from misrepresentantes.config import Settings, get_settings
from misrepresentantes.db import get_session
from misrepresentantes.main import create_app
from misrepresentantes.seed.generator import run as run_seed


def _test_settings() -> Settings:
    return Settings(
        _env_file=None,
        database_url="sqlite:///:memory:",
        app_secret="test-secret",
        env="local",
        rate_limit_per_minute=1000,
    )


@pytest.fixture
def engine() -> Generator[Engine]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=pool.StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Generator[Session]:
    with Session(engine) as session:
        yield session


@pytest.fixture
def seeded_engine() -> Generator[Engine]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=pool.StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    settings = _test_settings()
    settings.database_url = "sqlite:///:memory:"
    run_seed(settings, engine=engine)
    yield engine
    engine.dispose()


@pytest.fixture
def client(engine: Engine) -> Generator[TestClient]:
    settings = _test_settings()
    settings.database_url = "sqlite:///:memory:"
    SQLModel.metadata.create_all(engine)

    app = create_app()

    def override_get_session() -> Generator[Session]:
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_session] = override_get_session

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


@pytest.fixture
def seeded_client(seeded_engine: Engine) -> Generator[TestClient]:
    settings = _test_settings()
    settings.database_url = "sqlite:///:memory:"

    app = create_app()

    def override_get_session() -> Generator[Session]:
        with Session(seeded_engine) as session:
            yield session

    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_session] = override_get_session

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()

"""Pytest fixtures and helpers."""

from __future__ import annotations

import sqlite3
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, pool
from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel

from misrepresentantes.config import Settings, get_settings
from misrepresentantes.db import get_session
from misrepresentantes.ingest.loader import run as run_loader
from misrepresentantes.main import create_app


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


def _memory_engine() -> Engine:
    return create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=pool.StaticPool,
    )


def _sqlite_connection(engine: Engine) -> sqlite3.Connection:
    conn = engine.raw_connection().driver_connection
    assert isinstance(conn, sqlite3.Connection)
    return conn


@pytest.fixture(scope="session")
def loaded_template() -> Generator[Engine]:
    """The real dataset, loaded once per test session."""
    engine = _memory_engine()
    SQLModel.metadata.create_all(engine)
    run_loader(_test_settings(), engine=engine)
    yield engine
    engine.dispose()


@pytest.fixture
def seeded_engine(loaded_template: Engine) -> Generator[Engine]:
    """A private copy of the loaded dataset, so tests may write to it."""
    engine = _memory_engine()
    _sqlite_connection(loaded_template).backup(_sqlite_connection(engine))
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

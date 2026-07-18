"""Test fixtures: an in-process SQLite-backed SQLModel engine + TestClient app."""
from __future__ import annotations

import os
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

# Force settings to test values BEFORE importing app modules.
os.environ.setdefault("APP_SECRET", "test-secret-please-do-not-use-in-prod")
os.environ.setdefault("RUN_SEED", "false")
os.environ.setdefault("SEED_SOURCE", "dummy")
os.environ.setdefault("ENV", "local")

from app.config import get_settings  # noqa: E402
from app.db import session as db_session  # noqa: E402
from app.models import SQLModel  # noqa: E402


@pytest.fixture(scope="function")
def engine() -> Iterator[Any]:
    eng = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    SQLModel.metadata.create_all(eng)
    try:
        yield eng
    finally:
        eng.dispose()


@pytest.fixture(scope="function")
def session_factory(engine: Any) -> Iterator[sessionmaker[Session]]:
    return engine  # type: ignore[return-value]


@pytest.fixture(scope="function")
def session(engine: Any) -> Iterator[Session]:
    with Session(engine, future=True) as s:
        yield s


@pytest.fixture(scope="function")
def client(engine: Any) -> Iterator[TestClient]:
    # Wire the module-level engine to the test engine so app deps use it.
    db_session._engine = engine
    db_session._SessionFactory = sessionmaker(bind=engine, expire_on_commit=False, autoflush=False)

    # Clear settings cache so the URL switches to our in-memory engine for app modules
    # that read it at import time.
    get_settings.cache_clear()

    from app.main import create_app

    app = create_app()
    with TestClient(app) as c:
        yield c

    db_session._engine = None
    db_session._SessionFactory = None

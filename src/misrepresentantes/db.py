"""Database engine and session helpers."""

from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlmodel import Session

from misrepresentantes.config import Settings, get_settings


def make_engine(settings: Settings | None = None) -> Engine:
    s = settings or get_settings()
    return create_engine(s.database_url, connect_args={"check_same_thread": False})


def get_session() -> Generator[Session]:
    engine = make_engine()
    with Session(engine) as session:
        yield session

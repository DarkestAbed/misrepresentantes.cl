"""Database engine and session helpers."""

from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlmodel import Session

from misrepresentantes.config import Settings, get_settings

# One engine per process: creating one per request would drop connection
# pooling and pay connection setup on every hit.
_engine: Engine | None = None


def make_engine(settings: Settings | None = None) -> Engine:
    s = settings or get_settings()
    return create_engine(s.database_url, connect_args=_connect_args(s.database_url))


def _connect_args(database_url: str) -> dict[str, object]:
    # check_same_thread=False is needed for SQLite because Starlette's
    # threadpool shares the engine across threads; irrelevant elsewhere.
    if database_url.startswith("sqlite"):
        return {"check_same_thread": False}
    return {}


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        _engine = make_engine()
    return _engine


def get_session() -> Generator[Session]:
    with Session(get_engine()) as session:
        yield session

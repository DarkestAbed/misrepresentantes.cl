"""SQLAlchemy engine factory."""
from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.pool import NullPool

from app.config import Settings, get_settings


def make_engine(settings: Settings | None = None) -> Engine:
    s = settings or get_settings()
    return create_engine(
        s.database_url,
        poolclass=NullPool,
        pool_pre_ping=True,
        future=True,
    )

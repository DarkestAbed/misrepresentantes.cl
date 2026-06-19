"""Session dependency for FastAPI and helpers."""
from collections.abc import Iterator

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.db.engine import make_engine

_engine: Engine | None = None
_SessionFactory: sessionmaker[Session] | None = None


def init_engine() -> Engine:
    """Initialize the module-level engine. Idempotent."""
    global _engine, _SessionFactory
    if _engine is None:
        _engine = make_engine()
    if _SessionFactory is None:
        _SessionFactory = sessionmaker(bind=_engine, expire_on_commit=False, autoflush=False)
    return _engine


def get_session() -> Iterator[Session]:
    """FastAPI dependency: yield a SQLAlchemy session."""
    if _SessionFactory is None:
        init_engine()
    assert _SessionFactory is not None
    session = _SessionFactory()
    try:
        yield session
    finally:
        session.close()

"""Engine + session module tests."""
from app.db.engine import make_engine
from app.db.session import init_engine


def test_make_engine_returns_engine():
    from sqlalchemy.engine import Engine

    eng = make_engine()
    assert isinstance(eng, Engine)


def test_init_engine_is_idempotent():
    a = init_engine()
    b = init_engine()
    assert a is b


def test_get_session_yields_and_closes(engine):
    import pytest
    from app.db import session as db_session
    from app.db.session import get_session

    db_session._engine = engine
    db_session._SessionFactory = None
    init_engine()
    assert db_session._SessionFactory is not None

    gen = get_session()
    s = next(gen)
    assert s is not None
    with pytest.raises(StopIteration):
        next(gen)


def test_get_session_initializes_factory_when_none(engine):
    """If _SessionFactory is None at request time, get_session should initialize it."""
    from app.db import session as db_session
    from app.db.session import get_session

    db_session._engine = engine
    db_session._SessionFactory = None

    gen = get_session()
    s = next(gen)
    try:
        assert s is not None
        assert db_session._SessionFactory is not None
    finally:
        try:
            next(gen)
        except StopIteration:
            pass

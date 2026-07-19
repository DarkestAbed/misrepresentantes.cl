"""Tests for synthetic seeding."""

from __future__ import annotations

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session
from sqlmodel import select

from misrepresentantes.models import Commune, Office, Party, Representative
from misrepresentantes.seed.data import COMMUNES
from misrepresentantes.seed.generator import run as run_seed


def test_seed_counts(seeded_engine: Engine) -> None:
    with Session(seeded_engine) as session:
        offices = session.scalars(select(Office)).all()
        assert len(offices) == 6
        reps = session.scalars(select(Representative)).all()
        assert len(reps) == len(offices) * len(COMMUNES)
        communes = session.scalars(select(Commune)).all()
        assert len(communes) == len(COMMUNES)
        parties = session.scalars(select(Party)).all()
        assert len(parties) > 0


def test_seed_determinism() -> None:
    from sqlalchemy import create_engine, pool
    from sqlmodel import SQLModel

    engine1 = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=pool.StaticPool,
    )
    engine2 = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=pool.StaticPool,
    )
    SQLModel.metadata.create_all(engine1)
    SQLModel.metadata.create_all(engine2)

    from misrepresentantes.config import Settings

    settings = Settings(
        database_url="sqlite:///:memory:",
        app_secret="test-secret",
        env="local",
    )
    counts1 = run_seed(settings, force=True, engine=engine1)
    counts2 = run_seed(settings, force=True, engine=engine2)

    assert counts1 == counts2
    expected_reps = 6 * len(COMMUNES)
    assert counts1["representatives"] == expected_reps

    engine1.dispose()
    engine2.dispose()

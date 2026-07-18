"""Seed runner tests using SQLite."""
from datetime import date

import pytest
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Representative, SeedRun
from app.seed import runner as seed_runner
from app.seed.runner import SEED_VERSION, run


def test_run_seed_false_skips(monkeypatch, engine):
    monkeypatch.setenv("RUN_SEED", "false")
    get_settings.cache_clear()
    counts = run(engine=engine)
    assert counts == {}


def test_run_seeds_all_tables(monkeypatch, engine, session: Session):
    monkeypatch.setenv("RUN_SEED", "true")
    monkeypatch.setenv("SEED_SOURCE", "dummy")
    get_settings.cache_clear()
    counts = run(engine=engine)
    assert counts["regions"] == 16
    assert counts["communes"] >= 340
    assert counts["offices"] == 6
    assert counts["parties"] >= 10
    assert counts["representatives"] > 0
    run_row = session.query(SeedRun).filter(SeedRun.version == SEED_VERSION).one()
    assert run_row.completed_at is not None


def test_run_is_idempotent(monkeypatch, engine, session: Session):
    monkeypatch.setenv("RUN_SEED", "true")
    monkeypatch.setenv("SEED_SOURCE", "dummy")
    get_settings.cache_clear()
    run(engine=engine)
    reps_after_first = session.query(Representative).count()
    run(engine=engine)
    reps_after_second = session.query(Representative).count()
    assert reps_after_first == reps_after_second


def test_run_force_reseeds(monkeypatch, engine, session: Session):
    monkeypatch.setenv("RUN_SEED", "true")
    monkeypatch.setenv("SEED_SOURCE", "dummy")
    get_settings.cache_clear()
    run(engine=engine)
    monkeypatch.setenv("RUN_SEED", "force")
    get_settings.cache_clear()
    run(engine=engine)
    run_rows = session.query(SeedRun).filter(SeedRun.version == SEED_VERSION).all()
    assert len(run_rows) == 1


def test_run_with_servel_source_raises(monkeypatch, engine):
    monkeypatch.setenv("RUN_SEED", "true")
    monkeypatch.setenv("SEED_SOURCE", "servel")
    get_settings.cache_clear()
    with pytest.raises(Exception):
        run(engine=engine)


def test_already_seeded_helper(session: Session):
    session.add(SeedRun(version=SEED_VERSION, completed_at=date(2024, 1, 1), count_by_table={}))
    session.commit()
    assert seed_runner._already_seeded(session) is True


def test_wipe_seed_run_helper(session: Session):
    session.add(SeedRun(version=SEED_VERSION, completed_at=date(2024, 1, 1), count_by_table={}))
    session.commit()
    seed_runner._wipe_seed_run(session)
    session.commit()
    assert session.query(SeedRun).filter(SeedRun.version == SEED_VERSION).first() is None


def test_wipe_data_tables_clears_data(session: Session):
    from app.models import Commune, Office, Party, Province, Region, Representative

    session.add_all(
        [
            Region(name="X", roman_numeral="XX"),
            Province(name="Px", region_id=1),
            Commune(name="Cx", slug="cx", province_id=1),
            Party(name="Px", abbreviation="PX", color_hex="#000000", ideology_lean="x"),
            Office(code="ALCALDE", display_name="A", level="COMUNAL"),
        ]
    )
    session.flush()
    session.add(Representative(full_name="R", commune_id=1, office_id=1, party_id=1, period_start=date(2024, 1, 1)))
    session.commit()
    seed_runner._wipe_data_tables(session)
    assert session.query(Representative).count() == 0
    assert session.query(Commune).count() == 0
    assert session.query(Region).count() == 0

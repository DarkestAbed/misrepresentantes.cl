"""Tests for loading the published dataset."""

from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path

import pytest
from sqlalchemy import create_engine, func, pool
from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel, select

from misrepresentantes.config import Settings
from misrepresentantes.ingest.loader import (
    OFFICIALS_CSV,
    LoadError,
    display_name,
    parse_socials,
    region_label,
    run,
)
from misrepresentantes.ingest.reference import DISTRICT_SEATS, SENATE_SEATS
from misrepresentantes.lookup import commune_by_slug, representatives_for_commune
from misrepresentantes.models import Commune, DataRelease, Representative


def _settings(env: str = "local") -> Settings:
    return Settings(
        _env_file=None,
        database_url="sqlite:///:memory:",
        app_secret="production-secret-must-be-at-least-32-characters",
        env=env,
    )


def _empty_engine() -> Engine:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=pool.StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    return engine


def test_counts() -> None:
    engine = _empty_engine()
    counts = run(_settings(), engine=engine)
    engine.dispose()
    assert counts["communes"] == 346
    assert counts["provinces"] == 56
    assert counts["representatives.ALCALDE"] == 346
    assert counts["representatives.GOBERNADOR"] == 16
    assert counts["representatives.CORE"] == 302
    assert counts["representatives.DIPUTADO"] == sum(DISTRICT_SEATS.values()) == 155
    assert counts["representatives.SENADOR"] == sum(SENATE_SEATS.values()) == 50


def test_every_commune_has_its_full_set_of_representatives(seeded_engine: Engine) -> None:
    with Session(seeded_engine) as session:
        communes = session.scalars(select(Commune)).all()
        for commune in communes:
            loaded = commune_by_slug(session, commune.slug)
            assert loaded is not None
            codes = Counter(r.office.code for r in representatives_for_commune(session, loaded))
            assert codes["ALCALDE"] == 1, commune.slug
            assert codes["GOBERNADOR"] == 1, commune.slug
            assert codes["CONCEJAL"] >= 5, commune.slug
            assert codes["CORE"] >= 1, commune.slug
            assert codes["DIPUTADO"] in set(DISTRICT_SEATS.values()), commune.slug
            assert codes["SENADOR"] in set(SENATE_SEATS.values()), commune.slug


def test_santiago_constituencies(seeded_engine: Engine) -> None:
    with Session(seeded_engine) as session:
        commune = commune_by_slug(session, "santiago")
        assert commune is not None
        reps = representatives_for_commune(session, commune)
        by_office = Counter(r.office.code for r in reps)
        assert by_office["DIPUTADO"] == DISTRICT_SEATS[10]
        assert by_office["SENADOR"] == SENATE_SEATS[7]
        gobernador = next(r for r in reps if r.office.code == "GOBERNADOR")
        assert gobernador.full_name == "Claudio Orrego Larrain"
        assert gobernador.jurisdiction == "Región Metropolitana de Santiago"


def test_duplicates_are_merged(seeded_engine: Engine) -> None:
    with Session(seeded_engine) as session:
        assert (
            session.scalar(
                select(Representative).where(
                    Representative.source_id == "senado:rojo-edwards-silva"
                )
            )
            is None
        )
        rojo = session.scalar(
            select(Representative).where(
                Representative.source_id == "bcn:José_Manuel_Rojo_Edwards_Silva"
            )
        )
        assert rojo is not None
        # Email only came from the dropped Senado row; photo is BCN's own.
        assert rojo.email == "redwards@senado.cl"
        assert rojo.photo_url is not None and "bcn.cl" in rojo.photo_url
        platforms = {s.platform for s in rojo.social_accounts}
        assert "youtube" not in platforms  # the shared TV Senado channel is dropped


def test_renamed_communes_get_clean_slugs(seeded_engine: Engine) -> None:
    with Session(seeded_engine) as session:
        for slug, name in [
            ("cabo-de-hornos", "Cabo de Hornos"),
            ("llaillay", "Llaillay"),
            ("aysen", "Aysén"),
            ("antartica", "Antártica"),
        ]:
            commune = commune_by_slug(session, slug)
            assert commune is not None and commune.name == name


def test_release_is_recorded(seeded_engine: Engine) -> None:
    with Session(seeded_engine) as session:
        release = session.scalar(select(DataRelease))
        assert release is not None
        assert len(release.version) == 12
        assert release.source_date == "2026-07-20"


def test_rerun_replaces_content() -> None:
    engine = _empty_engine()
    first = run(_settings(), engine=engine)
    second = run(_settings(), engine=engine)
    assert first == second
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(DataRelease)) == 1
    engine.dispose()


def test_missing_seat_fails_without_writing(tmp_path: Path) -> None:
    with OFFICIALS_CSV.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        fields = reader.fieldnames
        rows = list(reader)
    dropped = next(i for i, r in enumerate(rows) if r["office_code"] == "DIPUTADO")
    del rows[dropped]
    broken = tmp_path / "officials.csv"
    with broken.open("w", encoding="utf-8", newline="") as fh:
        assert fields is not None
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    engine = _empty_engine()
    with pytest.raises(LoadError, match="Diputado seat counts wrong"):
        run(_settings(), engine=engine, officials_path=broken)
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(Commune)) == 0
    engine.dispose()


def test_blocked_in_production() -> None:
    with pytest.raises(RuntimeError, match="outside production"):
        run(_settings("production"))


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("SACHA RAZMILIC BURGOS", "Sacha Razmilic Burgos"),
        ("PEDRO PABLO ALVAREZ-SALAMANCA RAMIREZ", "Pedro Pablo Alvarez-Salamanca Ramirez"),
        ("MARIA JOSE DE LA FUENTE", "Maria Jose de la Fuente"),
        ("Vanessa Kaiser Barents-Von Hohenhagen", "Vanessa Kaiser Barents-Von Hohenhagen"),
    ],
)
def test_display_name(raw: str, expected: str) -> None:
    assert display_name(raw) == expected


def test_parse_socials_drops_unusable_links() -> None:
    raw = (
        "twitter=https://twitter.com/x ;facebook=http://facebook.com/Has Spaces;"
        "youtube=https://www.youtube.com/c/TVSENADOCHILE;web=example.cl;instagram=https://i.com/y"
    )
    assert parse_socials(raw) == {
        "twitter": "https://twitter.com/x",
        "instagram": "https://i.com/y",
    }


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Maule", "Región del Maule"),
        ("Metropolitana de Santiago", "Región Metropolitana de Santiago"),
        ("Ñuble", "Región de Ñuble"),
    ],
)
def test_region_label(name: str, expected: str) -> None:
    assert region_label(name) == expected


def test_committed_database_is_ready_to_ship() -> None:
    """The DB baked into the image matches the code's migrations and dataset.

    Fails when the CSVs or models changed without `uv run load-data`; the
    production Docker build runs the same check.
    """
    from misrepresentantes.ingest.verify import verify

    root = Path(__file__).resolve().parents[2]
    engine = create_engine(f"sqlite:///file:{root / 'misrepresentantes.db'}?mode=ro&uri=true")
    try:
        assert verify(engine, root / "alembic.ini") == []
    finally:
        engine.dispose()


def test_verify_reports_stale_database(seeded_engine: Engine) -> None:
    """verify() rejects a DB behind on migrations or holding another dataset."""
    from sqlalchemy import text

    from misrepresentantes.ingest.verify import verify

    root = Path(__file__).resolve().parents[2]
    with Session(seeded_engine) as session:
        session.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32))"))
        session.execute(text("INSERT INTO alembic_version VALUES ('100f0b15531d')"))
        release = session.scalar(select(DataRelease))
        assert release is not None
        release.version = "000000000000"
        session.commit()

    problems = verify(seeded_engine, root / "alembic.ini")
    assert len(problems) == 2
    assert "migration 100f0b15531d" in problems[0]
    assert "000000000000" in problems[1]


def test_loader_code_is_part_of_the_dataset_version(tmp_path: Path) -> None:
    from misrepresentantes.ingest import loader

    before = loader.dataset_version()
    changed = tmp_path / "reference.py"
    changed.write_text(loader._LOADER_SOURCES[1].read_text() + "\n# changed\n")
    original = loader._LOADER_SOURCES
    loader._LOADER_SOURCES = (original[0], changed)
    try:
        assert loader.dataset_version() != before
    finally:
        loader._LOADER_SOURCES = original

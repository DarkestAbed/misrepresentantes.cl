"""Seed runner: idempotently populates the database from a DataSource.

Run with: python -m app.seed.runner
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.config import RunSeed, get_settings
from app.db.engine import make_engine
from app.models import (
    Commune,
    Office,
    Pact,
    Party,
    Province,
    Region,
    Representative,
    RepresentativeContact,
    SeedRun,
)
from app.models.base import OfficeCode, OfficeLevel
from app.seed.sources import get_source

logger = logging.getLogger(__name__)

SEED_VERSION = "v1"


def _seed_regions(session: Session, data: list[dict]) -> dict[str, int]:
    out: dict[str, int] = {}
    for row in data:
        region = Region(name=row["name"], roman_numeral=row["roman_numeral"])
        session.add(region)
        session.flush()
        out[row["name"]] = region.id  # type: ignore[assignment]
    return out


def _seed_provinces(session: Session, data: list[dict], region_ids: dict[str, int]) -> dict[str, int]:
    out: dict[str, int] = {}
    for row in data:
        region_id = region_ids[row["region"]]
        prov = Province(name=row["name"], region_id=region_id)
        session.add(prov)
        session.flush()
        out[f"{row['region']}::{row['name']}"] = prov.id  # type: ignore[assignment]
    return out


def _seed_communes(
    session: Session, data: list[dict], province_ids: dict[str, int]
) -> dict[str, int]:
    out: dict[str, int] = {}
    for row in data:
        province_id = province_ids[f"{row['region']}::{row['province']}"]
        commune = Commune(
            name=row["name"],
            slug=row["slug"],
            province_id=province_id,
        )
        session.add(commune)
        session.flush()
        out[row["slug"]] = commune.id  # type: ignore[assignment]
    return out


def _seed_offices(session: Session, data: list[dict]) -> dict[str, int]:
    out: dict[str, int] = {}
    for row in data:
        office = Office(
            code=OfficeCode(row["code"]),
            display_name=row["display_name"],
            level=OfficeLevel(row["level"]),
        )
        session.add(office)
        session.flush()
        out[row["code"]] = office.id  # type: ignore[assignment]
    return out


def _seed_parties(session: Session, data: list[dict]) -> dict[str, int]:
    out: dict[str, int] = {}
    for row in data:
        party = Party(
            name=row["name"],
            abbreviation=row["abbreviation"],
            color_hex=row["color_hex"],
            ideology_lean=row["ideology_lean"],
        )
        session.add(party)
        session.flush()
        out[row["abbreviation"]] = party.id  # type: ignore[assignment]
    return out


def _seed_pacts(session: Session, data: list[dict]) -> dict[str, int]:
    out: dict[str, int] = {}
    for row in data:
        pact = Pact(name=row["name"], election_year=row["election_year"])
        session.add(pact)
        session.flush()
        out[row["name"]] = pact.id  # type: ignore[assignment]
    return out


def _seed_representatives(
    session: Session,
    data: list[dict],
    commune_ids: dict[str, int],
    office_ids: dict[str, int],
    party_ids: dict[str, int],
    pact_ids: dict[str, int],
) -> int:
    count = 0
    for row in data:
        commune_id = commune_ids[row["commune_slug"]]
        office_id = office_ids[row["office_code"]]
        party_id = party_ids.get(row.get("party_abbreviation", "")) if row.get("party_abbreviation") else None
        pact_id = pact_ids.get(row.get("pact_name", "")) if row.get("pact_name") else None
        rep = Representative(
            full_name=row["full_name"],
            rut=row.get("rut"),
            commune_id=commune_id,
            office_id=office_id,
            party_id=party_id,
            pact_id=pact_id,
            period_start=datetime.fromisoformat(row["period_start"]).date(),
            period_end=(
                datetime.fromisoformat(row["period_end"]).date()
                if row.get("period_end")
                else None
            ),
            term_number=row.get("term_number", 1),
            photo_url=row.get("photo_url"),
            bio_summary=row.get("bio_summary"),
            status=row.get("status", "EN_EJERCICIO"),
        )
        session.add(rep)
        session.flush()
        for contact in row.get("contacts", []):
            session.add(
                RepresentativeContact(
                    representative_id=rep.id,
                    kind=contact["kind"],
                    value=contact["value"],
                    is_verified=contact.get("is_verified", False),
                )
            )
        count += 1
    return count


def _record_seed_run(session: Session, counts: dict[str, int]) -> None:
    session.add(
        SeedRun(
            version=SEED_VERSION,
            completed_at=datetime.now(timezone.utc),
            count_by_table=counts,
        )
    )


def _already_seeded(session: Session) -> bool:
    return session.query(SeedRun).filter(SeedRun.version == SEED_VERSION).first() is not None


def _wipe_seed_run(session: Session) -> None:
    session.query(SeedRun).filter(SeedRun.version == SEED_VERSION).delete()


def _wipe_data_tables(session: Session) -> None:
    """Force: clear all data tables so a re-seed starts fresh.

    Order matters: leaves before roots.
    """
    from app.models import (
        AttendanceSession,
        AttendanceSummary,
        Fact,
        Initiative,
        RepresentativeContact,
        SocialAccount,
        Vote,
        WorkSummary,
        Representative,
        RollCall,
        Commune,
        Province,
        Party,
        Office,
        Region,
        Pact,
    )

    for model in (
        Vote,
        AttendanceSession,
        AttendanceSummary,
        Initiative,
        WorkSummary,
        Fact,
        RepresentativeContact,
        SocialAccount,
        RollCall,
        Representative,
        Commune,
        Province,
        Region,
        Office,
        Party,
        Pact,
    ):
        session.query(model).delete()
    session.commit()


def run(engine: Engine | None = None) -> dict[str, int]:
    """Run the seed. Returns row counts per table.

    Pass an explicit ``engine`` to use a different database (e.g. the test engine).
    """
    settings = get_settings()

    if settings.run_seed == RunSeed.FALSE:
        logger.info("RUN_SEED=false; skipping seed")
        return {}

    if engine is None:  # pragma: no cover
        engine = make_engine(settings)
    counts: dict[str, int] = {}

    with Session(engine, future=True) as session:
        if settings.run_seed != RunSeed.FORCE and _already_seeded(session):
            logger.info("Seed version %s already applied; nothing to do.", SEED_VERSION)
            return counts

        if settings.run_seed == RunSeed.FORCE:
            _wipe_data_tables(session)
            _wipe_seed_run(session)
            session.commit()

        source = get_source(settings.seed_source.value)
        if not isinstance(source, object):  # pragma: no cover
            raise RuntimeError("Source factory returned an invalid object")

        try:
            region_ids = _seed_regions(session, source.regions())
            counts["regions"] = len(region_ids)
            province_ids = _seed_provinces(session, source.provinces(), region_ids)
            counts["provinces"] = len(province_ids)
            commune_ids = _seed_communes(session, source.communes(), province_ids)
            counts["communes"] = len(commune_ids)
            office_ids = _seed_offices(session, source.offices())
            counts["offices"] = len(office_ids)
            party_ids = _seed_parties(session, source.parties())
            counts["parties"] = len(party_ids)
            pact_ids = _seed_pacts(session, source.pacts())
            counts["pacts"] = len(pact_ids)
            counts["representatives"] = _seed_representatives(
                session,
                source.representatives(),
                commune_ids,
                office_ids,
                party_ids,
                pact_ids,
            )
            _record_seed_run(session, counts)
            session.commit()
        except Exception:
            session.rollback()
            raise

    logger.info("Seed complete: %s", counts)
    return counts


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run()

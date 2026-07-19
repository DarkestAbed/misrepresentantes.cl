"""Deterministic synthetic seed generator for development.

Run with:
    uv run python -m misrepresentantes.seed.generator
"""

from __future__ import annotations

import logging
import random
import re
import unicodedata
from datetime import UTC, date, datetime

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session
from sqlmodel import select

from misrepresentantes.config import Env, Settings, get_settings
from misrepresentantes.db import make_engine
from misrepresentantes.models import (
    Commune,
    Office,
    Party,
    Province,
    Region,
    Representative,
    SeedRun,
    SocialAccount,
    Term,
)
from misrepresentantes.seed.data import (
    COMMUNES,
    FIRST_NAMES,
    JURISDICTIONS,
    LAST_NAMES,
    OFFICES,
    PARTIES,
    PROVINCES,
    REGIONS,
)

logger = logging.getLogger(__name__)
SEED_VERSION = "poc-v3"


def _slugify_email(value: str) -> str:
    normalized = "".join(
        c for c in unicodedata.normalize("NFKD", value) if not unicodedata.combining(c)
    )
    return re.sub(r"[^a-z0-9.]+", ".", normalized.lower().strip("."))


def _generate_unique_name(rng: random.Random, used: set[str]) -> str:
    while True:
        first = rng.choice(FIRST_NAMES)
        last1 = rng.choice(LAST_NAMES)
        last2 = rng.choice(LAST_NAMES)
        if last1 == last2:
            continue
        full = f"{first} {last1} {last2}"
        if full not in used:
            used.add(full)
            return full


def _seed_regions(session: Session) -> dict[str, int]:
    ids: dict[str, int] = {}
    for row in REGIONS:
        region = Region(name=row["name"], roman_numeral=row["roman_numeral"])
        session.add(region)
        session.flush()
        ids[row["name"]] = region.id  # type: ignore[assignment]
    return ids


def _seed_provinces(session: Session, region_ids: dict[str, int]) -> dict[str, int]:
    ids: dict[str, int] = {}
    for row in PROVINCES:
        province = Province(name=row["name"], region_id=region_ids[row["region"]])
        session.add(province)
        session.flush()
        ids[row["name"]] = province.id  # type: ignore[assignment]
    return ids


def _seed_communes(session: Session, province_ids: dict[str, int]) -> dict[str, int]:
    ids: dict[str, int] = {}
    for row in COMMUNES:
        commune = Commune(
            name=row["name"],
            slug=row["slug"],
            province_id=province_ids[row["province"]],
        )
        session.add(commune)
        session.flush()
        ids[row["slug"]] = commune.id  # type: ignore[assignment]
    return ids


def _seed_offices(session: Session) -> dict[str, int]:
    ids: dict[str, int] = {}
    for row in OFFICES:
        office = Office(code=row["code"], name=row["name"], level=row["level"])
        session.add(office)
        session.flush()
        ids[row["code"]] = office.id  # type: ignore[assignment]
    return ids


def _seed_parties(session: Session) -> dict[str, int]:
    ids: dict[str, int] = {}
    for row in PARTIES:
        party = Party(
            name=row["name"],
            abbreviation=row["abbreviation"],
            color_hex=row.get("color_hex"),
            spectrum=row.get("spectrum"),
        )
        session.add(party)
        session.flush()
        ids[str(row["abbreviation"])] = party.id  # type: ignore[assignment]
    return ids


def _term_dates(office_code: str, rng: random.Random) -> tuple[date, date]:
    if office_code in {"ALCALDE", "CONCEJAL", "CORE", "GOBERNADOR"}:
        start = date(2024, 6, 17)  # municipal/regional term approx start
        end = date(2028, 5, 31)
    elif office_code == "DIPUTADO":
        start = date(2022, 3, 11)
        end = date(2026, 3, 10)
    else:  # SENADOR
        start = date(2022, 3, 11)
        end = date(2030, 3, 10)

    jitter_days = rng.randint(-15, 15)
    start = date.fromordinal(start.toordinal() + jitter_days)
    return start, end


def _jurisdiction(office_code: str, commune_name: str, region_name: str) -> str:
    if office_code == "ALCALDE":
        return f"Municipio de {commune_name}"
    if office_code == "CONCEJAL":
        return f"Concejo Municipal de {commune_name}"
    if office_code in {"CORE", "GOBERNADOR"}:
        return region_name
    return random.choice(JURISDICTIONS[office_code])


def _social_url(platform: str, handle: str) -> str:
    if platform == "website":
        return f"https://{handle}.cl"
    return f"https://{platform}.com/{handle}"


def _seed_representatives(
    session: Session,
    rng: random.Random,
    commune_ids: dict[str, int],
    region_by_commune: dict[str, str],
    office_ids: dict[str, int],
    party_ids: dict[str, int],
) -> int:
    slug_list = list(commune_ids.keys())
    party_list = list(party_ids.keys())
    used_names: set[str] = set()
    used_emails: set[str] = set()
    count = 0

    for commune_slug in slug_list:
        commune_name = next(c["name"] for c in COMMUNES if c["slug"] == commune_slug)
        region_name = region_by_commune[commune_slug]

        for office_code in office_ids:
            full_name = _generate_unique_name(rng, used_names)
            base_email = _slugify_email(full_name)
            email = f"{base_email}@ejemplo.cl"
            if email in used_emails:
                email = f"{base_email}.{count}@ejemplo.cl"
            used_emails.add(email)

            party_abbr = rng.choice(party_list)
            jurisdiction = _jurisdiction(office_code, commune_name, region_name)
            start_date, end_date = _term_dates(office_code, rng)

            if rng.random() < 0.5:
                photo_url: str | None = (
                    f"https://randomuser.me/api/portraits/"
                    f"{'women' if rng.random() < 0.5 else 'men'}/"
                    f"{rng.randint(1, 99)}.jpg"
                )
            else:
                photo_url = None

            rep = Representative(
                full_name=full_name,
                email=email,
                photo_url=photo_url,
                jurisdiction=jurisdiction,
                commune_id=commune_ids[commune_slug],
                office_id=office_ids[office_code],
                party_id=party_ids[party_abbr],
            )
            session.add(rep)
            session.flush()

            term = Term(
                representative_id=rep.id,
                start_date=start_date,
                end_date=end_date,
            )
            session.add(term)

            chosen_platforms = ["facebook", "instagram", "linkedin", "website"]
            handle = _slugify_email(full_name).replace(".", "_")
            for platform in chosen_platforms:
                session.add(
                    SocialAccount(
                        representative_id=rep.id,
                        platform=platform,
                        url=_social_url(platform, handle),
                    )
                )

            count += 1

    return count


def _already_seeded(session: Session) -> bool:
    return session.scalar(select(SeedRun).where(SeedRun.version == SEED_VERSION)) is not None


def _wipe_data(session: Session) -> None:
    for model in (
        SocialAccount,
        Term,
        Representative,
        Commune,
        Province,
        Region,
        Office,
        Party,
        SeedRun,
    ):
        for row in session.scalars(select(model)).all():
            session.delete(row)
    session.commit()


def run(
    settings: Settings | None = None, force: bool = False, engine: Engine | None = None
) -> dict[str, int]:
    s = settings or get_settings()
    if s.env != Env.LOCAL and not force:
        raise RuntimeError("Seeding is only allowed in local environment")

    engine = engine or make_engine(s)
    rng = random.Random(42)

    with Session(engine) as session:
        if not force and _already_seeded(session):
            logger.info("Seed version %s already applied; skipping.", SEED_VERSION)
            return {}

        if force:
            _wipe_data(session)

        region_ids = _seed_regions(session)
        province_ids = _seed_provinces(session, region_ids)
        commune_ids = _seed_communes(session, province_ids)
        office_ids = _seed_offices(session)
        party_ids = _seed_parties(session)

        region_by_commune = {}
        for row in COMMUNES:
            region_by_commune[row["slug"]] = row["region"]

        rep_count = _seed_representatives(
            session, rng, commune_ids, region_by_commune, office_ids, party_ids
        )

        seed_run = SeedRun(
            version=SEED_VERSION,
            completed_at=datetime.now(UTC).isoformat(),
        )
        session.add(seed_run)
        session.commit()

    counts = {
        "regions": len(region_ids),
        "provinces": len(province_ids),
        "communes": len(commune_ids),
        "offices": len(office_ids),
        "parties": len(party_ids),
        "representatives": rep_count,
    }
    logger.info("Seed complete: %s", counts)
    return counts


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    counts = run()
    for table, count in counts.items():
        print(f"  {table}: {count}")


if __name__ == "__main__":
    main()

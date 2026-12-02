"""Load the published dataset into the database.

Inputs, both committed under `ingest/data/`:

* `geography.csv` — the 346 communes with province, region, diputado district
  and senate circunscripción (built by `scripts/build_geography.py`).
* `officials.csv` — snapshot of the scraper's `raw_information.csv`.

The load replaces every content table in one transaction, so it can be rerun
at will. It refuses to commit when the data breaks an invariant (seat counts,
unknown communes or parties), so a bad scrape cannot reach the site.

Run: `uv run alembic upgrade head && uv run load-data`
"""

from __future__ import annotations

import csv
import hashlib
import json
import logging
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path

from sqlalchemy import delete
from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel

from misrepresentantes.config import Env, Settings, get_settings
from misrepresentantes.db import make_engine
from misrepresentantes.ingest.reference import (
    DISTRICT_SEATS,
    DUPLICATE_ROWS,
    OFFICES,
    PARTIES,
    REGION_ROMAN_NUMERALS,
    SENATE_SEATS,
)
from misrepresentantes.models import (
    Commune,
    CoreCircumscription,
    DataRelease,
    District,
    Office,
    Party,
    Province,
    Region,
    Representative,
    SenateCircumscription,
    SocialAccount,
    Term,
)

logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).resolve().parent / "data"
GEOGRAPHY_CSV = DATA_DIR / "geography.csv"
OFFICIALS_CSV = DATA_DIR / "officials.csv"
MANIFEST_JSON = DATA_DIR / "manifest.json"

# Deleted children first so foreign keys never dangle mid-transaction.
CONTENT_TABLES: list[type[SQLModel]] = [
    SocialAccount,
    Term,
    Representative,
    Commune,
    CoreCircumscription,
    SenateCircumscription,
    District,
    Province,
    Region,
    Party,
    Office,
    DataRelease,
]

# Shared, non-personal links the Senado site attaches to every senator.
IGNORED_SOCIAL_URLS = {"https://www.youtube.com/c/TVSENADOCHILE"}

_ROMAN_SUFFIX = re.compile(r"^(.*?)\s+([IVX]+)$", re.IGNORECASE)
_NAME_PARTICLES = {"de", "del", "la", "las", "los", "y", "e", "von", "van", "der"}


class LoadError(RuntimeError):
    """The input data breaks an invariant; nothing was written."""


@dataclass
class _Official:
    row: dict[str, str]
    socials: dict[str, str] = field(default_factory=dict)


def _key(name: str) -> str:
    s = "".join(
        c for c in unicodedata.normalize("NFKD", name) if not unicodedata.combining(c)
    ).lower()
    return re.sub(r"[^a-z0-9]+", "", s)


def display_name(name: str) -> str:
    """Title-case SERVEL's upper-case names; leave already-cased names alone."""
    name = " ".join(name.split())
    if not name.isupper():
        return name

    def word(w: str, first: bool) -> str:
        if not first and w.lower() in _NAME_PARTICLES:
            return w.lower()
        return "-".join(p.capitalize() for p in w.split("-"))

    return " ".join(word(w, i == 0) for i, w in enumerate(name.split()))


def region_label(name: str) -> str:
    """'Maule' -> 'Región del Maule', 'Metropolitana de Santiago' -> 'Región Metropolitana de Santiago'."""
    if name.startswith("Metropolitana"):
        return f"Región {name}"
    if name.startswith(("Libertador", "Maule", "Biobío")):
        return f"Región del {name}"
    return f"Región de {name}"


def parse_socials(raw: str) -> dict[str, str]:
    """'twitter=URL;facebook=URL' -> {'twitter': URL, ...}, dropping unusable links."""
    out: dict[str, str] = {}
    for part in raw.split(";"):
        platform, _, url = part.partition("=")
        platform, url = platform.strip().lower(), url.strip()
        if not platform or not url or " " in url or url in IGNORED_SOCIAL_URLS:
            continue
        if not url.startswith(("http://", "https://")):
            continue
        out.setdefault(platform, url)
    return out


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def data_version(*paths: Path) -> str:
    digest = hashlib.sha256()
    for path in paths:
        digest.update(path.read_bytes())
    return digest.hexdigest()[:12]


# Code that shapes the loaded rows (corrections, labels, seat rules): a change
# to it changes the dataset even when the CSVs do not.
_LOADER_SOURCES = (
    Path(__file__),
    Path(__file__).with_name("reference.py"),
)


def dataset_version(
    geography_path: Path = GEOGRAPHY_CSV, officials_path: Path = OFFICIALS_CSV
) -> str:
    """Fingerprint of everything that determines the loaded data."""
    return data_version(geography_path, officials_path, *_LOADER_SOURCES)


def _merge_duplicates(rows: list[dict[str, str]]) -> list[_Official]:
    by_id = {r["source_id"]: _Official(r, parse_socials(r["socials"])) for r in rows}
    for drop_id, keep_id in DUPLICATE_ROWS.items():
        dropped, kept = by_id.pop(drop_id, None), by_id.get(keep_id)
        if dropped is None or kept is None:
            raise LoadError(f"Duplicate rule {drop_id} -> {keep_id} matches no row")
        for column, value in dropped.row.items():
            if value and not kept.row.get(column):
                kept.row[column] = value
        for platform, url in dropped.socials.items():
            kept.socials.setdefault(platform, url)
    return list(by_id.values())


def _core_circ_name(raw: str, province_names: dict[str, str]) -> str:
    """'Cautin Ii' -> 'Cautín II', using the accented province spelling."""
    base, suffix = raw, ""
    match = _ROMAN_SUFFIX.match(raw)
    if match:
        base, suffix = match.group(1), " " + match.group(2).upper()
    base = province_names.get(_key(base), base)
    return f"{base}{suffix}"


def _check_seats(label: str, counts: Counter[int], expected: dict[int, int]) -> None:
    wrong = {k: (counts.get(k, 0), v) for k, v in expected.items() if counts.get(k, 0) != v}
    extra = set(counts) - set(expected)
    if wrong or extra:
        detail = ", ".join(f"{k}: {got} of {want}" for k, (got, want) in sorted(wrong.items()))
        raise LoadError(f"{label} seat counts wrong ({detail}; unknown {sorted(extra)})")


def _load(
    session: Session,
    geography: list[dict[str, str]],
    officials: list[dict[str, str]],
    manifest: dict[str, str],
    version: str,
) -> dict[str, int]:
    for table in CONTENT_TABLES:
        session.execute(delete(table))

    # --- geography -----------------------------------------------------------
    regions: dict[int, Region] = {}
    provinces: dict[tuple[int, str], Province] = {}
    districts: dict[int, District] = {}
    senate_circs: dict[int, SenateCircumscription] = {}
    communes: dict[str, Commune] = {}  # keyed by SERVEL slug, as officials.csv is
    commune_rows: dict[str, dict[str, str]] = {}

    for g in geography:
        order = int(g["region_order"])
        region = regions.get(order)
        if region is None:
            region = Region(
                name=g["region_name"],
                roman_numeral=REGION_ROMAN_NUMERALS[order],
                sort_order=order,
            )
            session.add(region)
            session.flush()
            regions[order] = region

        province = provinces.get((order, g["province_name"]))
        if province is None:
            province = Province(name=g["province_name"], region_id=region.id)
            session.add(province)
            session.flush()
            provinces[(order, g["province_name"])] = province

        number = int(g["district"])
        if number not in districts:
            districts[number] = District(number=number)
            session.add(districts[number])

        circ_number = int(g["senate_circumscription"])
        if circ_number not in senate_circs:
            senate_circs[circ_number] = SenateCircumscription(
                number=circ_number,
                region_id=region.id,
            )
            session.add(senate_circs[circ_number])
        session.flush()

        commune = Commune(
            name=g["commune_name"],
            slug=g["commune_slug"],
            cut=g["cut"],
            province_id=province.id,
            district_id=districts[number].id,
            senate_circumscription_id=senate_circs[circ_number].id,
        )
        session.add(commune)
        communes[g["servel_slug"]] = commune
        commune_rows[g["servel_slug"]] = g
    session.flush()

    region_by_commune = {slug: regions[int(g["region_order"])] for slug, g in commune_rows.items()}
    province_names = {_key(p.name): p.name for p in provinces.values()}

    # --- offices and parties -------------------------------------------------
    offices = {o["code"]: Office(**o) for o in OFFICES}
    parties = {p["abbreviation"]: Party(**p) for p in PARTIES}
    session.add_all([*offices.values(), *parties.values()])
    session.flush()

    # --- officials -----------------------------------------------------------
    people = _merge_duplicates(officials)

    # CORE rows repeat each consejero once per commune of their circunscripción:
    # those repeats define the circunscripción's communes, then collapse to one.
    core_circs: dict[tuple[int, str], CoreCircumscription] = {}
    core_people: dict[tuple[int, str, str], _Official] = {}
    others: list[_Official] = []
    for person in people:
        row = person.row
        if row["office_code"] != "CORE":
            others.append(person)
            continue
        slug = row["commune_slug"]
        if slug not in communes:
            raise LoadError(f"CORE row {row['source_id']} has unknown commune {slug!r}")
        region = region_by_commune[slug]
        raw_name = row["jurisdiction"].split(" - ", 1)[-1]
        circ_key = (region.sort_order, _core_circ_name(raw_name, province_names))
        circ = core_circs.get(circ_key)
        if circ is None:
            circ = CoreCircumscription(region_id=region.id, name=circ_key[1])
            session.add(circ)
            session.flush()
            core_circs[circ_key] = circ
        current = communes[slug].core_circumscription_id
        if current not in (None, circ.id):
            raise LoadError(f"Commune {slug!r} falls in two CORE circunscripciones")
        communes[slug].core_circumscription_id = circ.id
        core_people.setdefault((*circ_key, _key(row["full_name"])), person)

    missing_core = [s for s, c in communes.items() if c.core_circumscription_id is None]
    if missing_core:
        raise LoadError(f"Communes without CORE circunscripción: {missing_core[:5]}")
    circ_by_id = {c.id: c for c in core_circs.values()}

    reps: list[tuple[Representative, _Official]] = []
    for person in others + list(core_people.values()):
        row = person.row
        code = row["office_code"]
        if code not in offices:
            raise LoadError(f"Unknown office {code!r} in {row['source_id']}")
        party_code = row["party_abbreviation"] or None
        if party_code is not None and party_code not in parties:
            raise LoadError(f"Unknown party {party_code!r} in {row['source_id']}")

        rep = Representative(
            full_name=display_name(row["full_name"]),
            email=row["email"] or None,
            photo_url=row["photo_url"] or None,
            pacto=display_name(row["pacto"]) if row["pacto"] else None,
            source_url=row["source_url"] or None,
            source_id=row["source_id"],
            office_id=offices[code].id,
            party_id=parties[party_code].id if party_code else None,
        )

        if code in ("ALCALDE", "CONCEJAL", "CORE", "GOBERNADOR"):
            slug = row["commune_slug"]
            if slug not in communes:
                raise LoadError(f"{row['source_id']} has unknown commune {slug!r}")
            commune = communes[slug]
            region = region_by_commune[slug]
            if code == "ALCALDE":
                rep.commune_id = commune.id
                rep.jurisdiction = f"Municipalidad de {commune.name}"
            elif code == "CONCEJAL":
                rep.commune_id = commune.id
                rep.jurisdiction = f"Concejo Municipal de {commune.name}"
            elif code == "CORE":
                circ = circ_by_id[commune.core_circumscription_id]
                rep.core_circumscription_id = circ.id
                rep.jurisdiction = f"Circunscripción provincial {circ.name}"
            else:
                rep.region_id = region.id
                rep.jurisdiction = region_label(region.name)
        elif code == "DIPUTADO":
            number = int(row["district"])
            if number not in districts:
                raise LoadError(f"{row['source_id']} has unknown district {number}")
            rep.district_id = districts[number].id
            rep.jurisdiction = f"Distrito {number}"
        else:  # SENADOR
            number = int(row["circunscripcion"])
            if number not in senate_circs:
                raise LoadError(f"{row['source_id']} has unknown circunscripción {number}")
            circ_region = next(
                r for r in regions.values() if r.id == senate_circs[number].region_id
            )
            rep.senate_circumscription_id = senate_circs[number].id
            rep.jurisdiction = f"Circunscripción {number}, {region_label(circ_region.name)}"
        reps.append((rep, person))

    # --- invariants ----------------------------------------------------------
    by_office = Counter(rep.office_id for rep, _ in reps)
    office_by_id = {o.id: code for code, o in offices.items()}
    counts_by_code = {office_by_id[k]: v for k, v in by_office.items()}
    alcaldes = Counter(rep.commune_id for rep, _ in reps if rep.office_id == offices["ALCALDE"].id)
    if len(alcaldes) != len(communes) or max(alcaldes.values()) != 1:
        raise LoadError("Expected exactly one alcalde per commune")
    gobernadores = Counter(
        rep.region_id for rep, _ in reps if rep.office_id == offices["GOBERNADOR"].id
    )
    if len(gobernadores) != len(regions) or max(gobernadores.values()) != 1:
        raise LoadError("Expected exactly one gobernador per region")
    district_number = {d.id: n for n, d in districts.items()}
    _check_seats(
        "Diputado",
        Counter(district_number[r.district_id] for r, _ in reps if r.district_id is not None),
        DISTRICT_SEATS,
    )
    senate_number = {c.id: n for n, c in senate_circs.items()}
    _check_seats(
        "Senado",
        Counter(
            senate_number[r.senate_circumscription_id]
            for r, _ in reps
            if r.senate_circumscription_id is not None
        ),
        SENATE_SEATS,
    )

    # --- write representatives ----------------------------------------------
    social_count = 0
    for rep, person in reps:
        session.add(rep)
        session.flush()
        session.add(
            Term(
                representative_id=rep.id,
                start_date=date.fromisoformat(person.row["term_start_date"]),
                end_date=date.fromisoformat(person.row["term_end_date"]),
            )
        )
        for platform, url in person.socials.items():
            session.add(SocialAccount(representative_id=rep.id, platform=platform, url=url))
            social_count += 1

    session.add(
        DataRelease(
            version=version,
            loaded_at=datetime.now(UTC).isoformat(timespec="seconds"),
            source_date=manifest.get("officials_scraped_on"),
        )
    )

    counts: dict[str, int] = {
        "regions": len(regions),
        "provinces": len(provinces),
        "communes": len(communes),
        "districts": len(districts),
        "senate_circumscriptions": len(senate_circs),
        "core_circumscriptions": len(core_circs),
        "representatives": len(reps),
        "social_accounts": social_count,
    }
    counts.update({f"representatives.{k}": v for k, v in sorted(counts_by_code.items())})
    return counts


def run(
    settings: Settings | None = None,
    *,
    engine: Engine | None = None,
    geography_path: Path = GEOGRAPHY_CSV,
    officials_path: Path = OFFICIALS_CSV,
    manifest_path: Path = MANIFEST_JSON,
) -> dict[str, int]:
    """Replace the database's content with the dataset. Returns row counts."""
    s = settings or get_settings()
    if s.env == Env.PRODUCTION:
        raise RuntimeError(
            "Data loading is only allowed outside production; ship the built DB instead"
        )

    geography = read_csv(geography_path)
    officials = read_csv(officials_path)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    version = dataset_version(geography_path, officials_path)

    engine = engine or make_engine(s)
    with Session(engine) as session:
        counts = _load(session, geography, officials, manifest, version)
        session.commit()

    logger.info("Loaded data release %s: %s", version, counts)
    return counts


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    counts = run()
    for table, count in counts.items():
        print(f"  {table}: {count}")


if __name__ == "__main__":
    main()

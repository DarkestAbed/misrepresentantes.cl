"""Canonical row schema for the scrape output.

Each `OfficialRow` represents a single term for a single person in a single
office. A person re-elected to the same office appears as two rows (different
`term_start_date`); the downstream ingest is responsible for collapsing them
into one `Representative` with multiple `Term` rows.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date
from typing import Any

# Office codes must match the `Office.code` values in src/misrepresentantes/seed/data.py
OFFICE_ALCALDE = "ALCALDE"
OFFICE_CONCEJAL = "CONCEJAL"
OFFICE_CORE = "CORE"
OFFICE_GOBERNADOR = "GOBERNADOR"
OFFICE_DIPUTADO = "DIPUTADO"
OFFICE_SENADOR = "SENADOR"

ALL_OFFICE_CODES: tuple[str, ...] = (
    OFFICE_ALCALDE,
    OFFICE_CONCEJAL,
    OFFICE_CORE,
    OFFICE_GOBERNADOR,
    OFFICE_DIPUTADO,
    OFFICE_SENADOR,
)

COMUNA_OFFICES: frozenset[str] = frozenset({OFFICE_ALCALDE, OFFICE_CONCEJAL})
REGION_OFFICES: frozenset[str] = frozenset({OFFICE_CORE, OFFICE_GOBERNADOR})
NACIONAL_OFFICES: frozenset[str] = frozenset({OFFICE_DIPUTADO, OFFICE_SENADOR})


@dataclass
class OfficialRow:
    """One elected official holding one office for one term."""

    full_name: str
    office_code: str

    # Territory. At least one of these is set per office:
    commune_slug: str | None = None
    region_name: str | None = None
    district: int | None = None  # for DIPUTADO
    circunscripcion: int | None = None  # for SENADOR

    # Human-readable summary (e.g. "Municipio de Santiago", "Distrito 11").
    # Computed by the orchestrator when missing.
    jurisdiction: str = ""

    # Contact / media
    photo_url: str | None = None
    email: str | None = None
    party_abbreviation: str | None = None  # e.g. "PS", "UDI", "IND"
    pacto: str | None = None  # coalition, from SERVEL bulletins

    # Term
    term_start_date: date | None = None
    term_end_date: date | None = None

    # Provenance
    source_url: str = ""
    # Free-form provenance notes (which scraper produced this row, what page).
    notes: str = ""
    # socials stored as "k=v;k=v" pairs to keep the CSV single-cell.
    # Keys: twitter, facebook, instagram, youtube, website, tiktok, phone, email2
    socials: str = ""
    # Raw source identity; used by the merge step to find duplicate rows.
    source_id: str = ""

    # Issues the orchestrator should surface in _scrape_notes.md.
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        # Serialize date as ISO so csv.DictWriter writes it cleanly.
        for k in ("term_start_date", "term_end_date"):
            if d[k] is not None:
                d[k] = d[k].isoformat()
        return d


# Ordered column list for csv.DictWriter; matches the schema documented in the plan.
CSV_COLUMNS: tuple[str, ...] = (
    "full_name",
    "office_code",
    "commune_slug",
    "region_name",
    "district",
    "circunscripcion",
    "jurisdiction",
    "photo_url",
    "email",
    "party_abbreviation",
    "pacto",
    "term_start_date",
    "term_end_date",
    "source_url",
    "socials",
    "source_id",
    "notes",
    "warnings",
)

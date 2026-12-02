"""Parser for the SERVEL 2024 election results (Power BI XLSX downloads).

Source: app.powerbi.com dashboards linked from
https://www.servel.cl/centro-de-datos-gk7l/resultados-electorales-historicos-gw3/
Each office has its own dashboard with a "Descargar datos de elección" button
that produces a zip containing an XLSX with sheets Votación, Votación por
comuna, Participación, Descripción votantes.

We use the **"Votación por comuna"** sheet — pre-aggregated at commune level
and including a winner marker column. The schema varies per office, so we
look up column positions by name rather than hard-coding indices.

Schemas (Votación por comuna sheet, 0-based):

    ALCALDES        — 13 cols; winner marker "Cargo"=="ALCALDE"
    CONCEJALES      — 15 cols; "Cargo"=="CONCEJAL" (incl. Subpacto, Nro.voto)
    CORE            — 15 cols; "Cargo"=="CONSEJERO REGIONAL " (trailing space)
    GOBERNADORES 1V — 13 cols; "Resultado"=="ELECTO"
    GOBERNADORES 2V — 14 cols; "Cargo"=="GOBERNADOR REGIONAL"

Multi-seat offices (CONCEJAL, CORE) yield multiple winners per commune/province
(typically 6-10 Concejales per commune, 16-28 COREs per region). Each winner
becomes one `OfficialRow`. For Gobernador (a single-winner regional office),
the same person appears with one row per commune; we dedupe to one row per
(region, person) pair after parsing.
"""

from __future__ import annotations

import logging
import re
from collections import Counter
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import openpyxl

from .models import (
    OFFICE_ALCALDE,
    OFFICE_CONCEJAL,
    OFFICE_CORE,
    OFFICE_GOBERNADOR,
    OfficialRow,
)
from .names import canonicalize, slugify
from .names import strip_accents as _strip_accents

log = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CACHE_DIR = PROJECT_ROOT / "scrape_data" / ".cache" / "servel_pbi"

# Term start dates per 24horas.cl reporting on the 2024 election cycle.
ALCALDE_CONCEJAL_TERM_START = date(2024, 12, 6)
GOBERNADOR_CORE_TERM_START = date(2025, 1, 6)
TERM_YEARS = 4


# ---------------------------------------------------------------------------
# Schema definitions
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ColumnMap:
    """0-based column positions in the Votación por comuna sheet."""
    nro_region: int
    region: int
    distrito: int | None  # for ALCALDE / CONCEJAL / GOB
    circunscripcion_provincial: int | None  # for CORE
    comuna: int
    pacto: int
    subpacto: int | None
    partido: int
    nro_voto: int | None
    nombres: int
    ap_pat: int
    ap_mat: int
    votos: int
    winner_col: int
    winner_marker: str  # string (will be .strip() compared)


def _schema_alcaldes() -> ColumnMap:
    return ColumnMap(
        nro_region=0, region=1, distrito=3, circunscripcion_provincial=None,
        comuna=4, pacto=6, subpacto=None, partido=7, nro_voto=None,
        nombres=8, ap_pat=9, ap_mat=10, votos=11,
        winner_col=12, winner_marker="ALCALDE",
    )


def _schema_concejales() -> ColumnMap:
    return ColumnMap(
        nro_region=0, region=1, distrito=3, circunscripcion_provincial=None,
        comuna=4, pacto=6, subpacto=7, partido=8, nro_voto=9,
        nombres=10, ap_pat=11, ap_mat=12, votos=13,
        winner_col=14, winner_marker="CONCEJAL",
    )


def _schema_core() -> ColumnMap:
    return ColumnMap(
        nro_region=0, region=1, distrito=None, circunscripcion_provincial=3,
        comuna=4, pacto=6, subpacto=7, partido=8, nro_voto=9,
        nombres=10, ap_pat=11, ap_mat=12, votos=13,
        winner_col=14, winner_marker="CONSEJERO REGIONAL",  # strip handles trailing space
    )


def _schema_gob_1v() -> ColumnMap:
    return ColumnMap(
        nro_region=0, region=1, distrito=3, circunscripcion_provincial=None,
        comuna=4, pacto=6, subpacto=None, partido=7, nro_voto=None,
        nombres=8, ap_pat=9, ap_mat=10, votos=11,
        winner_col=12, winner_marker="ELECTO",
    )


def _schema_gob_2v() -> ColumnMap:
    return ColumnMap(
        nro_region=0, region=1, distrito=3, circunscripcion_provincial=None,
        comuna=4, pacto=6, subpacto=None, partido=7, nro_voto=8,
        nombres=9, ap_pat=10, ap_mat=11, votos=12,
        winner_col=13, winner_marker="GOBERNADOR REGIONAL",
    )


@dataclass(frozen=True)
class OfficeConfig:
    office_code: str
    xlsx_path: Path
    sheet_name: str
    schema: ColumnMap
    term_start: date
    # Single-winner office: dedupe to one row per (region, person).
    single_winner_per_region: bool = False


OFFICE_FILES: list[OfficeConfig] = [
    OfficeConfig(
        office_code=OFFICE_ALCALDE,
        xlsx_path=CACHE_DIR / "2024_10_Alcaldes_Datos_Eleccion/2024_10_Alcaldes_Datos_Eleccion.xlsx",
        sheet_name="Votación por comuna",
        schema=_schema_alcaldes(),
        term_start=ALCALDE_CONCEJAL_TERM_START,
    ),
    OfficeConfig(
        office_code=OFFICE_CONCEJAL,
        xlsx_path=CACHE_DIR / "2024_10_Concejales_DatosEleccion/2024_10_Concejales_DatosEleccion.xlsx",
        sheet_name="Votación por comuna",
        schema=_schema_concejales(),
        term_start=ALCALDE_CONCEJAL_TERM_START,
    ),
    OfficeConfig(
        office_code=OFFICE_CORE,
        xlsx_path=CACHE_DIR / "2024_10_ConsejerosRegionales_DatosEleccion/2024_10_ConsejerosRegionales_DatosEleccion.xlsx",
        sheet_name="Votación por comuna",
        schema=_schema_core(),
        term_start=GOBERNADOR_CORE_TERM_START,
    ),
    OfficeConfig(
        office_code=OFFICE_GOBERNADOR,
        xlsx_path=CACHE_DIR / "2024_10_GobernadoresRegionales_Datos_Eleccion/2024_10_GobernadoresRegionales_Datos_Eleccion.xlsx",
        sheet_name="Votación por comuna",
        schema=_schema_gob_1v(),
        term_start=GOBERNADOR_CORE_TERM_START,
        single_winner_per_region=True,
    ),
]


def _gob_2v_config() -> OfficeConfig:
    return OfficeConfig(
        office_code=OFFICE_GOBERNADOR,
        xlsx_path=CACHE_DIR / "2024_11_GobernadoresRegionales_2V_Datos_Eleccion/2024_11_GobernadoresRegionales_2V_Datos_Eleccion.xlsx",
        sheet_name="Votación por comuna",
        schema=_schema_gob_2v(),
        term_start=GOBERNADOR_CORE_TERM_START,
        single_winner_per_region=True,
    )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _norm(s: str) -> str:
    s = _strip_accents(s.lower())
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _region_canonical(servvel_region: str) -> str:
    """SERVEL writes regions with prefixes (DE / DEL / METROPOLITANA).
    Strip the prefix and title-case, matching the seed/data.py names."""
    raw = servvel_region.strip()
    no_prefix = re.sub(r"^(DE|DEL|METROPOLITANA)\s+", "", raw, flags=re.IGNORECASE)
    return no_prefix.title()


def _parse_int(v) -> int | None:
    if v is None or v == "":
        return None
    try:
        return int(v)
    except (ValueError, TypeError):
        return None


def _xlsx_data_rows(xlsx_path: Path, sheet_name: str):
    """Yield data rows, skipping metadata/title/header rows. The header row is
    detected by the presence of "Nombres" in a cell."""
    wb = openpyxl.load_workbook(xlsx_path, read_only=True)
    ws = wb[sheet_name]
    header_row_idx = None
    for i, row in enumerate(ws.iter_rows(values_only=True)):
        if row and any(isinstance(v, str) and v.lower() == "nombres" for v in row if v):
            header_row_idx = i
            break
    if header_row_idx is None:
        raise ValueError(f"No 'Nombres' header found in {xlsx_path}::{sheet_name}")
    yield from ws.iter_rows(min_row=header_row_idx + 2, values_only=True)


# ---------------------------------------------------------------------------
# Party mapping (delegated to lookups.find_party_abbrev)
# ---------------------------------------------------------------------------
# We import lazily so this module stays import-safe even if the lookup module
# isn't yet built (e.g. during a fresh checkout before `uv sync`).


def _party_abbrev(servvel_party: str | None) -> str | None:
    """Return the canonical abbreviation from seed/data.py, or None for
    Independientes and unknown parties. Delegates to the shared lookup in
    scripts.scrape_sources.lookups, which also handles SERVEL/Bcn aliases.
    """
    from .lookups import find_party_abbrev

    if not servvel_party:
        return None
    return find_party_abbrev(servvel_party)


# ---------------------------------------------------------------------------
# Main scraper
# ---------------------------------------------------------------------------

def scrape_office(cfg: OfficeConfig) -> list[OfficialRow]:
    """Read one XLSX and emit one OfficialRow per elected official.

    For comuna/region offices, the row count matches the number of elected
    seats (1 Alcalde per commune, ~6-10 Concejales per commune, etc.). For
    Gobernador (a single-winner regional office), SERVEL emits one row per
    (region, person, commune) — we dedupe to one row per (region, person).
    """
    if not cfg.xlsx_path.exists():
        raise FileNotFoundError(f"Missing XLSX for {cfg.office_code}: {cfg.xlsx_path}")
    log.info(f"scraping {cfg.office_code} from {cfg.xlsx_path.name}")
    rows: list[OfficialRow] = []
    seen: set[tuple[str, ...]] = set()
    s = cfg.schema
    end_date = date(
        cfg.term_start.year + TERM_YEARS,
        cfg.term_start.month,
        cfg.term_start.day,
    )
    for raw in _xlsx_data_rows(cfg.xlsx_path, cfg.sheet_name):
        if raw is None or raw[0] is None:
            continue
        if not isinstance(raw[s.winner_col], str):
            continue
        if raw[s.winner_col].strip() != s.winner_marker:
            continue
        nombres = raw[s.nombres]
        ap_pat = raw[s.ap_pat]
        ap_mat = raw[s.ap_mat]
        if not nombres:
            continue
        # Skip "VOTOS NULOS" / "VOTOS EN BLANCO" pseudo-rows
        if "voto" in str(nombres).lower():
            continue
        full_name = canonicalize(f"{nombres} {ap_pat or ''} {ap_mat or ''}".strip())

        commune_raw = raw[s.comuna]
        region_raw = raw[s.region]
        pacto = raw[s.pacto] if isinstance(raw[s.pacto], str) else None
        partido = raw[s.partido] if isinstance(raw[s.partido], str) else None
        votes = _parse_int(raw[s.votos])

        commune_slug = slugify(commune_raw) if commune_raw else None
        region_name = _region_canonical(region_raw) if region_raw else None
        party_abbrev = _party_abbrev(partido)
        warnings: list[str] = []
        if not commune_slug and cfg.office_code in (OFFICE_ALCALDE, OFFICE_CONCEJAL):
            warnings.append("no commune name in row")
        if not region_name:
            warnings.append("no region name in row")
        if partido and not party_abbrev:
            # Independientes are not an "unknown party" — they're legitimately
            # unaffiliated. Only warn for truly unknown parties.
            upper = partido.strip().upper()
            if not (
                upper == "IND"
                or upper.startswith("IND ")
                or upper.startswith("INDEPENDIENTE")
                or "CANDIDATURA INDEPENDIENTE" in upper
            ):
                warnings.append(f"unknown party {partido!r}")

        # Dedup key
        if cfg.single_winner_per_region:
            dedup_key = ("region", region_name or "", slugify(full_name))
        else:
            dedup_key = (commune_slug or "", slugify(full_name))
        if dedup_key in seen:
            continue
        seen.add(dedup_key)

        # Build jurisdiction
        jurisdiction = ""
        if cfg.office_code == OFFICE_ALCALDE and commune_raw:
            jurisdiction = f"Municipio de {commune_raw.title()}"
        elif cfg.office_code == OFFICE_CONCEJAL and commune_raw:
            jurisdiction = f"Concejo Municipal de {commune_raw.title()}"
        elif cfg.office_code == OFFICE_CORE and region_name:
            circunscripcion = raw[s.circunscripcion_provincial] if s.circunscripcion_provincial is not None else None
            if circunscripcion:
                jurisdiction = f"{region_name} - {circunscripcion.title()}"
            else:
                jurisdiction = region_name
        elif cfg.office_code == OFFICE_GOBERNADOR and region_name:
            jurisdiction = f"Gobernación Regional de {region_name}"

        rows.append(
            OfficialRow(
                full_name=full_name,
                office_code=cfg.office_code,
                commune_slug=commune_slug,
                region_name=region_name,
                jurisdiction=jurisdiction,
                party_abbreviation=party_abbrev,
                pacto=pacto.strip() if pacto else None,
                term_start_date=cfg.term_start,
                term_end_date=end_date,
                source_url=(
                    "https://www.servel.cl/centro-de-datos-gk7l/resultados-electorales-historicos-gw3/"
                ),
                source_id=f"servel_pbi:{cfg.office_code}:{cfg.xlsx_path.name}:{commune_slug or region_name}:{slugify(full_name)}",
                notes=f"votos={votes}" if votes is not None else "",
                warnings=warnings,
            )
        )
    log.info(f"  -> {len(rows)} rows for {cfg.office_code}")
    return rows


def scrape_gob_2v() -> list[OfficialRow]:
    """Second-round Gobernador is the canonical 2024-11-24 set. There were
    only 2 runoffs in 2024: RM (Orrego vs Orrego) and Aysén."""
    cfg = _gob_2v_config()
    if not cfg.xlsx_path.exists():
        log.warning(f"Missing 2v Gobernador XLSX: {cfg.xlsx_path}")
        return []
    return scrape_office(cfg)


def scrape_all() -> list[OfficialRow]:
    """Run all 4 commune/region + 1 gob-2v scrapers and return merged list."""
    rows: list[OfficialRow] = []
    for cfg in OFFICE_FILES:
        rows.extend(scrape_office(cfg))
    rows.extend(scrape_gob_2v())
    log.info(f"Total: {len(rows)} OfficialRow from SERVEL PBI XLSX")
    return rows


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    rows = scrape_all()
    print(f"\n=== {len(rows)} total rows ===")
    by_office = Counter(r.office_code for r in rows)
    for k, v in sorted(by_office.items()):
        print(f"  {k}: {v}")
    print("\n=== 5 sample rows ===")
    for r in rows[:5]:
        print(f"  {r.office_code:11s} {r.full_name:40s} {r.commune_slug or '-':20s} {r.party_abbreviation or '-':5s} {r.region_name or '-'}")
    print("\n=== 5 last rows ===")
    for r in rows[-5:]:
        print(f"  {r.office_code:11s} {r.full_name:40s} {r.commune_slug or '-':20s} {r.party_abbreviation or '-':5s} {r.region_name or '-'}")
    warnings_total = sum(len(r.warnings) for r in rows)
    print(f"\n=== {warnings_total} warnings across {len(rows)} rows ===")
    samples = []
    for r in rows:
        for w in r.warnings:
            if len(samples) < 15:
                samples.append((r.office_code, r.full_name, w))
    for s in samples:
        print(f"  {s}")

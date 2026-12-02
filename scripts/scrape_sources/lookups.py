"""Lookup tables derived from src/misrepresentantes/seed/data.py.

These are used to canonicalize the scraped values onto the same identifiers
that the existing DB schema uses. They are computed once at import time.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from .names import strip_accents

# Locate the seed data file. The project layout: scripts/ is a sibling of src/,
# so ../../src/misrepresentantes/seed/data.py.
_SEED_DATA_PATH = (
    Path(__file__).resolve().parent.parent.parent / "src" / "misrepresentantes" / "seed" / "data.py"
)


def _normalize_lookup_key(s: str) -> str:
    """Loose-match key: lowercase, no accents, collapsed whitespace."""
    if not s:
        return ""
    s = strip_accents(s.lower())
    s = " ".join(s.split())
    return s


@lru_cache(maxsize=1)
def load_seed_lookups() -> dict[str, object]:
    """Import the seed/data.py module and extract the lookup structures we need.

    We import it (rather than re-parse the source) so we get the same exact
    values the rest of the app uses. The module is plain Python literals, so
    importing it has no side effects beyond a small memory footprint.
    """
    import importlib.util
    import sys

    spec = importlib.util.spec_from_file_location("seed_data", _SEED_DATA_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not load seed data from {_SEED_DATA_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules["seed_data"] = module
    spec.loader.exec_module(module)

    return {
        "regions": list(module.REGIONS),  # [{name, roman_numeral}, ...]
        "communes": list(module.COMMUNES),  # [{name, province, region, slug}, ...]
        "offices": list(module.OFFICES),  # [{code, name, level}, ...]
        "parties": list(module.PARTIES),  # [{name, abbreviation, color_hex, spectrum}, ...]
    }


def valid_office_codes() -> set[str]:
    return {o["code"] for o in load_seed_lookups()["offices"]}  # type: ignore[union-attr]


def valid_commune_slugs() -> set[str]:
    return {c["slug"] for c in load_seed_lookups()["communes"]}  # type: ignore[union-attr]


def valid_region_names() -> set[str]:
    return {r["name"] for r in load_seed_lookups()["regions"]}  # type: ignore[union-attr]


def valid_party_abbreviations() -> set[str]:
    return {p["abbreviation"] for p in load_seed_lookups()["parties"]}  # type: ignore[union-attr]


def commune_name_to_slug() -> dict[str, str]:
    """Map canonical commune name -> slug. Keys are normalized for fuzzy match."""
    out: dict[str, str] = {}
    for c in load_seed_lookups()["communes"]:  # type: ignore[union-attr]
        out[_normalize_lookup_key(c["name"])] = c["slug"]
    return out


def party_name_to_abbreviation() -> dict[str, str]:
    """Map full party name -> abbreviation. Keys are normalized for fuzzy match."""
    out: dict[str, str] = {}
    for p in load_seed_lookups()["parties"]:  # type: ignore[union-attr]
        out[_normalize_lookup_key(p["name"])] = p["abbreviation"]

    # SERVEL and BCN use aliases / short forms that don't match the seed names.
    # These are documented overrides — keep them in sync with the new parties
    # added in seed/data.py.
    out.setdefault(_normalize_lookup_key("Demócratas Chile"), "PDC")
    out.setdefault(_normalize_lookup_key("Democratas Chile"), "PDC")
    out.setdefault(_normalize_lookup_key("Democratas"), "PDC")
    out.setdefault(_normalize_lookup_key("Partido Humanista"), "AH")
    out.setdefault(_normalize_lookup_key("Partido Acción Humanista"), "AH")
    out.setdefault(_normalize_lookup_key("Partido Accion Humanista"), "AH")
    out.setdefault(_normalize_lookup_key("Acción Humanista"), "AH")
    out.setdefault(_normalize_lookup_key("Accion Humanista"), "AH")
    out.setdefault(_normalize_lookup_key("Partido Alianza Verde Popular"), "AH")
    out.setdefault(_normalize_lookup_key("Alianza Verde Popular"), "AH")
    out.setdefault(_normalize_lookup_key("Amarillos por Chile"), "AH")
    out.setdefault(_normalize_lookup_key("Movimiento Amarillos por Chile"), "AH")
    out.setdefault(_normalize_lookup_key("Partido de los Trabajadores Revolucionarios"), "AH")
    out.setdefault(_normalize_lookup_key("Trabajadores Revolucionarios"), "AH")
    out.setdefault(_normalize_lookup_key("Partido Popular"), "POP")
    out.setdefault(_normalize_lookup_key("Igualdad"), "IG")
    out.setdefault(_normalize_lookup_key("Partido Social Cristiano"), "PSC")
    out.setdefault(_normalize_lookup_key("Partido Radical Socialdemócrata"), "RSD")
    out.setdefault(_normalize_lookup_key("Radical Social Demócrata"), "RSD")
    out.setdefault(_normalize_lookup_key("Partido de la Gente"), "PDG")
    return out


def region_name_lookup() -> dict[str, str]:
    """Map any reasonable region alias -> canonical region name from seed/data.py."""
    out: dict[str, str] = {}
    for r in load_seed_lookups()["regions"]:  # type: ignore[union-attr]
        canonical = r["name"]
        out[_normalize_lookup_key(canonical)] = canonical
        # Common short forms used by SERVEL and Senado
        if "Metropolitana" in canonical:
            out[_normalize_lookup_key("Región Metropolitana de Santiago")] = canonical
            out[_normalize_lookup_key("Region Metropolitana")] = canonical
        if "Aisén" in canonical or "Aysen" in canonical:
            out[_normalize_lookup_key("Aysén")] = canonical
            out[_normalize_lookup_key("Aisen")] = canonical
    return out


def find_commune_slug(servvel_name: str) -> str | None:
    """Return the canonical slug for a SERVEL-style commune name, or None if unknown."""
    key = _normalize_lookup_key(servvel_name)
    return commune_name_to_slug().get(key)


def find_party_abbrev(servvel_party_name: str) -> str | None:
    """Return the canonical party abbreviation, or None for independents / unknowns.

    Independientes are mapped to None. Unknown parties are also None; the
    scraper may emit a `pacto` value instead and a warning into the row.
    """
    if not servvel_party_name:
        return None
    raw = servvel_party_name.strip()
    # Independientes come in many flavors; treat as no party.
    # IMPORTANT: only treat the *whole* party name as independiente;
    # "Unión Demócrata Independiente" (UDI) contains the substring
    # "Independiente" but is a real party.
    upper = raw.upper()
    if (
        upper == "IND"
        or upper.startswith("IND ")
        or upper.startswith("INDEPENDIENTE")
        or "CANDIDATURA INDEPENDIENTE" in upper
    ):
        return None
    abbrev = party_name_to_abbreviation().get(_normalize_lookup_key(raw))
    if abbrev is not None:
        return abbrev
    # Try without "Partido " prefix / various suffixes
    for prefix in ("Partido ", "PARTIDO "):
        if raw.startswith(prefix):
            stripped = raw[len(prefix):]
            abbrev = party_name_to_abbreviation().get(_normalize_lookup_key(stripped))
            if abbrev is not None:
                return abbrev
    # Try prepending "Partido " (BCN drops it for some parties, e.g. "Por la Democracia")
    for prefix in ("Partido ", "PARTIDO "):
        prepended = prefix + raw
        abbrev = party_name_to_abbreviation().get(_normalize_lookup_key(prepended))
        if abbrev is not None:
            return abbrev
    # Try without " de Chile" / " de Ch" suffix
    for suffix in (" de Chile", " DE CHILE", " de Ch", " Chile"):
        if raw.endswith(suffix):
            stripped = raw[: -len(suffix)]
            abbrev = party_name_to_abbreviation().get(_normalize_lookup_key(stripped))
            if abbrev is not None:
                return abbrev
            for prefix in ("Partido ", "PARTIDO "):
                abbrev = party_name_to_abbreviation().get(
                    _normalize_lookup_key(prefix + stripped)
                )
                if abbrev is not None:
                    return abbrev
    # Try removing parentheticals like "(Evópoli)" or "(PDC)"
    paren_match = re.match(r"^(.*?)\s*\([^)]+\)\s*$", raw)
    if paren_match:
        stripped = paren_match.group(1).strip()
        abbrev = party_name_to_abbreviation().get(_normalize_lookup_key(stripped))
        if abbrev is not None:
            return abbrev
        for prefix in ("Partido ", "PARTIDO "):
            abbrev = party_name_to_abbreviation().get(
                _normalize_lookup_key(prefix + stripped)
            )
            if abbrev is not None:
                return abbrev
    return None


def find_region_name(servvel_region: str) -> str | None:
    return region_name_lookup().get(_normalize_lookup_key(servvel_region))

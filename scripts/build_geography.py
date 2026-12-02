"""Build the committed geography table from SERVEL's territorial export.

Inputs (both under `scrape_data/.cache/`, not committed):

* `territorios.zip` -> `territorios.json`: SERVEL's 2025 election territory
  table, one row per polling table, carrying region, senate circunscripción,
  district, province and commune for each one.
* `comunas_chile_cut.csv`: commune names with accents and their CUT code
  (INE's official commune code), which SERVEL's upper-case names lack.

Output: `src/misrepresentantes/ingest/data/geography.csv`, one row per commune
(346). The app's loader reads that file; this script only needs rerunning when
the electoral map changes.

CORE circunscripciones are not in the SERVEL file, so they are derived from the
scraped officials CSV by `ingest.loader` instead.

Run: `uv run python -m scripts.build_geography`
"""

from __future__ import annotations

import csv
import json
import re
import unicodedata
import zipfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CACHE = PROJECT_ROOT / "scrape_data" / ".cache"
OUTPUT = PROJECT_ROOT / "src" / "misrepresentantes" / "ingest" / "data" / "geography.csv"

COLUMNS = [
    "cut",
    "commune_slug",
    "servel_slug",
    "commune_name",
    "province_name",
    "region_order",
    "region_name",
    "district",
    "senate_circumscription",
]

# SERVEL's region labels are upper case without accents ("DEL BIOBIO"); the
# app shows the official short names.
REGION_NAMES: dict[int, str] = {
    1: "Arica y Parinacota",
    2: "Tarapacá",
    3: "Antofagasta",
    4: "Atacama",
    5: "Coquimbo",
    6: "Valparaíso",
    7: "Metropolitana de Santiago",
    8: "Libertador General Bernardo O'Higgins",
    9: "Maule",
    10: "Ñuble",
    11: "Biobío",
    12: "La Araucanía",
    13: "Los Ríos",
    14: "Los Lagos",
    15: "Aysén del General Carlos Ibáñez del Campo",
    16: "Magallanes y de la Antártica Chilena",
}

# SERVEL's `orden_region` follows the circunscripción order, which puts Ñuble
# 16th; the app orders regions north to south.
SERVEL_REGION_TO_ORDER: dict[str, int] = {
    "DE ARICA Y PARINACOTA": 1,
    "DE TARAPACA": 2,
    "DE ANTOFAGASTA": 3,
    "DE ATACAMA": 4,
    "DE COQUIMBO": 5,
    "DE VALPARAISO": 6,
    "METROPOLITANA DE SANTIAGO": 7,
    "DEL LIBERTADOR GENERAL BERNARDO O'HIGGINS": 8,
    "DEL MAULE": 9,
    "DE ÑUBLE": 10,
    "DEL BIOBIO": 11,
    "DE LA ARAUCANIA": 12,
    "DE LOS RIOS": 13,
    "DE LOS LAGOS": 14,
    "DE AYSEN DEL GENERAL CARLOS IBAÑEZ DEL CAMPO": 15,
    "DE MAGALLANES Y DE LA ANTARTICA CHILENA": 16,
}


# SERVEL spelling -> CUT-file spelling, where the two disagree.
SERVEL_TO_CUT_NAME: dict[str, str] = {
    "AYSEN": "Aisén",
    "CABO DE HORNOS(EX-NAVARINO)": "Cabo de Hornos",
    "COYHAIQUE": "Coihaique",
    "LLAY-LLAY": "Llaillay",
    "MARCHIGUE": "Marchihue",
    "PAIHUANO": "Paiguano",
    "TREHUACO": "Treguaco",
}

# Display names that differ from the CUT file (the municipalities' own spelling).
DISPLAY_NAME_OVERRIDES: dict[str, str] = {
    "Aisén": "Aysén",
    "Coihaique": "Coyhaique",
}

# Province names that `_title` cannot accent on its own.
PROVINCE_ACCENTS: dict[str, str] = {
    "Antartica Chilena": "Antártica Chilena",
    "Aysen": "Aysén",
    "Biobio": "Biobío",
    "Capitan Prat": "Capitán Prat",
    "Cautin": "Cautín",
    "Chiloe": "Chiloé",
    "Concepcion": "Concepción",
    "Copiapo": "Copiapó",
    "Curico": "Curicó",
    "Diguillin": "Diguillín",
    "Limari": "Limarí",
    "Ultima Esperanza": "Última Esperanza",
    "Valparaiso": "Valparaíso",
}

# Communes missing from the CUT file.
MISSING_CUT_ROWS: list[dict[str, str]] = [
    {"cut_comuna": "12202", "comuna": "Antártica"},
]


def _key(name: str) -> str:
    """Accent- and punctuation-insensitive comparison key ('ñ' kept as 'n')."""
    s = "".join(
        c for c in unicodedata.normalize("NFKD", name) if not unicodedata.combining(c)
    ).lower()
    return re.sub(r"[^a-z0-9]+", "", s)


def slugify(name: str) -> str:
    """Same rule as `scripts.scrape_sources.names.slugify`, so slugs match the CSV."""
    s = "".join(
        c for c in unicodedata.normalize("NFKD", name.lower()) if not unicodedata.combining(c)
    )
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def _title(name: str) -> str:
    small = {"de", "del", "la", "las", "los", "y", "e"}
    words = name.lower().split()
    return " ".join(w if (i and w in small) else w.capitalize() for i, w in enumerate(words))


def build() -> list[dict[str, str]]:
    with zipfile.ZipFile(CACHE / "territorios.zip") as zf:
        territory = json.loads(zf.read("territorios.json"))

    with (CACHE / "comunas_chile_cut.csv").open(encoding="utf-8") as fh:
        cut_rows = list(csv.DictReader(fh, delimiter=";")) + MISSING_CUT_ROWS
    cut_by_key = {_key(r["comuna"]): r for r in cut_rows}

    communes: dict[str, dict[str, str]] = {}
    for row in territory:
        name = row["comuna"]
        if name in communes:
            continue
        cut = cut_by_key.get(_key(SERVEL_TO_CUT_NAME.get(name, name)))
        if cut is None:
            raise SystemExit(f"Commune {name!r} from SERVEL has no CUT match")
        order = SERVEL_REGION_TO_ORDER[row["region"]]
        display = DISPLAY_NAME_OVERRIDES.get(cut["comuna"], cut["comuna"])
        province = _title(row["provincia"])
        communes[name] = {
            "cut": cut["cut_comuna"],
            # Public URL slug, from the display name.
            "commune_slug": slugify(display),
            # Slug of SERVEL's spelling: the key the officials CSV uses.
            "servel_slug": slugify(name),
            "commune_name": display,
            "province_name": PROVINCE_ACCENTS.get(province, province),
            "region_order": str(order),
            "region_name": REGION_NAMES[order],
            "district": str(int(row["distrito"].split()[-1])),
            "senate_circumscription": str(row["orden_cirsen"]),
        }

    slugs = [c["commune_slug"] for c in communes.values()]
    if len(set(slugs)) != len(slugs):
        raise SystemExit("Duplicate public commune slugs")
    if len(communes) != len(cut_rows):
        raise SystemExit(f"Expected {len(cut_rows)} communes, got {len(communes)}")
    return sorted(communes.values(), key=lambda r: int(r["cut"]))


def main() -> None:
    rows = build()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} communes to {OUTPUT.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()

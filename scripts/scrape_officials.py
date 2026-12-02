"""Orchestrator: runs all per-source scrapers, merges, and writes the CSV.

This is the entrypoint that populates `scrape_data/raw_information.csv`.

Per-source scrapers (each returns `list[OfficialRow]`):
  - servel_pbi.py  : 4 commune/region offices + Gobernador 2V (from SERVEL PBI XLSX)
  - senado.py      : 50 senators (from senado.cl listing + per-senator Next.js page)
  - camara.py      : 156 diputados (from camara.cl directorio + fichas)
  - bcn.py         : 155 diputados + 50 senators (from bcn.cl wiki; used as fallback
                     for the camara.cl Cloudflare block, and for richer data)

Merge strategy (see `scrape_sources/merge.py`):
  - Each scraper tags its rows with a `source_id` like "servel_pbi:ALCALDE:..."
    or "bcn:Jorge_Alessandri_Vergara".
  - Camara rows that are empty (Cloudflare-blocked fichas) are dropped.
  - Remaining rows are grouped by (office, normalized_name, term_start, geo)
    and merged: the most complete + most authoritative row is the base, and
    missing fields are filled from secondary sources.
  - The CSV contains one row per scraped official-term; downstream ingest
    handles dedup by (office, term) tuple.

Output: `scrape_data/raw_information.csv` with the columns defined in
`models.CSV_COLUMNS`, plus `scrape_data/_scrape_notes.md` summarizing results.
"""

from __future__ import annotations

import argparse
import csv
import logging
import sys
import time
from collections import Counter
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.scrape_sources.bcn import scrape_all as scrape_bcn  # noqa: E402
from scripts.scrape_sources.camara import scrape as scrape_camara  # noqa: E402
from scripts.scrape_sources.merge import merge_rows  # noqa: E402
from scripts.scrape_sources.models import CSV_COLUMNS, OfficialRow  # noqa: E402
from scripts.scrape_sources.senado import scrape as scrape_senado  # noqa: E402
from scripts.scrape_sources.servel_pbi import scrape_all as scrape_servel  # noqa: E402

log = logging.getLogger(__name__)

OUTPUT_DIR = PROJECT_ROOT / "scrape_data"
CSV_PATH = OUTPUT_DIR / "raw_information.csv"
NOTES_PATH = OUTPUT_DIR / "_scrape_notes.md"


def write_csv(rows: list[OfficialRow], path: Path) -> None:
    """Write OfficialRow list to CSV using the canonical column order."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for row in rows:
            d = row.to_dict()
            # Serialize warnings as a joined string
            d["warnings"] = ";".join(d.get("warnings", []))
            writer.writerow(d)
    log.info(f"wrote {len(rows)} rows to {path}")


def write_notes(notes: list[str], path: Path) -> None:
    """Write a human-readable scrape summary."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(notes) + "\n", encoding="utf-8")
    log.info(f"wrote scrape notes to {path}")


def summarize(rows: list[OfficialRow]) -> list[str]:
    """Generate a summary suitable for _scrape_notes.md."""
    out: list[str] = ["# Scrape run summary", ""]
    out.append(f"_Generated: {date.today().isoformat()}_")
    out.append("")
    out.append(f"Total rows: **{len(rows)}**")
    by_office = Counter(r.office_code for r in rows)
    out.append("")
    out.append("## Rows by office")
    for code, n in sorted(by_office.items()):
        out.append(f"- {code}: {n}")
    out.append("")
    # Field coverage
    out.append("## Field coverage (null rates)")
    fields = [
        "commune_slug", "region_name", "district", "circunscripcion",
        "photo_url", "email", "party_abbreviation", "socials",
    ]
    for f in fields:
        n_null = sum(1 for r in rows if not getattr(r, f))
        out.append(f"- {f}: {n_null}/{len(rows)} null ({100*n_null/len(rows):.1f}%)")
    out.append("")
    # Per-source-kind breakdown
    out.append("## Coverage by office and source kind")
    out.append("")
    out.append("| Office | Total | senado | camara | bcn | servel_pbi | merged |")
    out.append("|---|---|---|---|---|---|---|")
    for code in sorted(by_office.keys()):
        office_rows = [r for r in rows if r.office_code == code]
        by_kind: Counter = Counter()
        for r in office_rows:
            sid = r.source_id or ""
            if sid.startswith("merged:"):
                by_kind["merged"] += 1
            elif ":" in sid:
                by_kind[sid.split(":", 1)[0]] += 1
        out.append(
            f"| {code} | {len(office_rows)} | {by_kind.get('senado', 0)} | "
            f"{by_kind.get('camara', 0)} | {by_kind.get('bcn', 0)} | "
            f"{by_kind.get('servel_pbi', 0)} | {by_kind.get('merged', 0)} |"
        )
    out.append("")
    # Warnings
    total_warnings = sum(len(r.warnings) for r in rows)
    out.append(f"## Warnings: {total_warnings} total across {len(rows)} rows")
    if total_warnings:
        sample = []
        for r in rows:
            for w in r.warnings:
                if len(sample) < 20:
                    sample.append(f"- {r.office_code} {r.full_name}: {w}")
        out.extend(sample)
    return out


def scrape_servel_pbi() -> list[OfficialRow]:
    log.info("=== SERVEL PBI (commune/region offices) ===")
    return scrape_servel()


def scrape_senators() -> list[OfficialRow]:
    log.info("=== SENADO (current senators) ===")
    return scrape_senado()


def scrape_diputados() -> list[OfficialRow]:
    log.info("=== CAMARA (current diputados) ===")
    return scrape_camara()


def scrape_bcn_parliamentarians() -> list[OfficialRow]:
    log.info("=== BCN (parliamentarians, fallback) ===")
    return scrape_bcn()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "--only",
        choices=["servel", "senado", "camara", "bcn", "all"],
        default="all",
        help="Run only one scraper (default: all).",
    )
    parser.add_argument(
        "--csv",
        type=Path,
        default=CSV_PATH,
        help=f"Output CSV path (default: {CSV_PATH})",
    )
    parser.add_argument(
        "--notes",
        type=Path,
        default=NOTES_PATH,
        help=f"Output notes path (default: {NOTES_PATH})",
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true", help="Enable debug logging"
    )
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    started = time.time()
    all_rows: list[OfficialRow] = []

    if args.only in ("servel", "all"):
        all_rows.extend(scrape_servel_pbi())
    if args.only in ("senado", "all"):
        all_rows.extend(scrape_senators())
    if args.only in ("camara", "all"):
        all_rows.extend(scrape_diputados())
    if args.only in ("bcn", "all"):
        all_rows.extend(scrape_bcn_parliamentarians())

    # Merge: drop empty camara rows, dedup (name+term+geo) across sources,
    # fill missing fields from secondary sources. See scrape_sources/merge.py.
    pre_merge = len(all_rows)
    merged = merge_rows(all_rows)
    log.info(f"merge: {pre_merge} -> {len(merged)} rows "
             f"({pre_merge - len(merged)} duplicates removed)")

    # Sort for determinism: office, region, district, name
    def _sort_key(r: OfficialRow) -> tuple:
        return (
            r.office_code,
            r.region_name or "",
            r.circunscripcion or 0,
            r.district or 0,
            r.commune_slug or "",
            r.full_name,
        )

    merged.sort(key=_sort_key)
    write_csv(merged, args.csv)
    write_notes(summarize(merged), args.notes)

    elapsed = time.time() - started
    log.info(f"\n=== Done in {elapsed:.1f}s. {len(all_rows)} rows ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

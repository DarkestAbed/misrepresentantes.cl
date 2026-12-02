"""Merge deduplicates rows from multiple sources covering the same person/term.

Why merge:
  - Senado.cl (50 rows) and BCN (50 rows) both list current senators; the union
    has 100 rows but only 91 unique (name, term_start) keys. We merge them into
    one row that takes the best field from each source.
  - Camara.cl (157 rows) and BCN (155 rows) both list current diputados. Camara
    rows are mostly empty because Camara's per-ficha pages are Cloudflare-gated
    from this IP; BCN has all the data we need. The merge filters empty Camara
    rows and keeps BCN rows intact (or fills gaps from any non-empty Camara row).

Merge key:
  (office_code, slugify(full_name), term_start_date, district or circunscripcion)

Within a group, fields are filled from the most-complete row first; ties broken
by source priority (senado > camara > bcn > servel). `source_id` is rewritten to
`merged:<office>:<key>` and the original source_ids are concatenated into
`notes` for provenance.

Camara rows that have no useful data (all of email, photo, region, district,
party are null) are dropped before merging.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import replace

from .models import OFFICE_DIPUTADO, OFFICE_SENADOR, OfficialRow
from .names import strip_accents as _strip_accents

# Higher = preferred. Used as a tiebreaker when multiple rows cover the same
# person and have equally complete field coverage.
SOURCE_PRIORITY: dict[str, int] = {
    "senado": 100,
    "camara": 80,
    "bcn": 60,
    "servel_pbi": 40,
}


def _norm_name(name: str) -> str:
    """Aggressive normalization: lowercase, no accents, single-spaced.

    Used to compute merge keys. We can't just use slugify(name) because BCN
    gives "Alejandro Javier Bernales Maldonado" while Camara gives "Alejandro
    Bernales" — both refer to the same person but their slugified forms differ.

    For a name with N tokens, the merge key is the first 2 tokens (first name +
    paternal surname). This matches Chilean naming: the first surname is unique
    enough to disambiguate. We additionally strip accents and lowercase.
    """
    if not name:
        return ""
    s = _strip_accents(name.lower())
    # Drop non-letter chars (keep spaces)
    s = re.sub(r"[^a-z\s]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _person_name_key(name: str) -> str:
    """Identity key for a normalized name: first + last token (falls back to
    the whole name for single-word names). Used everywhere a person is keyed."""
    tokens = name.split()
    return f"{tokens[0]} {tokens[-1]}" if len(tokens) >= 2 else name


def _merge_key(r: OfficialRow) -> tuple:
    """Stable identity key for merge: (office, firstname+paternal, geo).

    We do NOT include term_start_date because Senado and BCN can disagree on
    which term a senator is currently serving (Senado's parser may pick an
    earlier period, BCN's listing always has the most recent). The term is
    reconciled in _fill_from() by preferring BCN.

    For parliamentarians the geo is district (diputados) or circunscripcion
    (senadores); for comuna/region offices it's commune_slug or region_name.
    """
    name = _norm_name(r.full_name)
    # First + last token = "firstname paternal_surname". Falls back to one
    # token if the name is single-word.
    name_key = _person_name_key(name)

    # Use district/circunscripcion for parliamentarians; commune_slug or
    # region_name for other offices.
    geo = r.district or r.circunscripcion or r.commune_slug or r.region_name or ""

    return (
        r.office_code,
        name_key,
        geo,
    )


def _row_completeness(r: OfficialRow) -> int:
    """Count non-null/non-empty fields; used to pick the "best" base row in a
    merge group. Higher = more complete."""
    n = 0
    for f in (
        r.photo_url, r.email, r.party_abbreviation, r.region_name,
        r.district, r.circunscripcion, r.socials, r.commune_slug,
    ):
        if f:
            n += 1
    if r.term_start_date and r.term_end_date:
        n += 1
    return n


def _source_kind(source_id: str) -> str:
    if not source_id:
        return ""
    return source_id.split(":", 1)[0]


def _is_empty_camara_row(r: OfficialRow) -> bool:
    """Camara rows that are entirely empty mean the ficha page was Cloudflare-
    blocked; they have no useful data. Skip them in the merge.

    Also drop "junk" rows where the name is a section label (not a person)
    or where the source is clearly from a navigation menu, not a person.
    """
    name = r.full_name.strip().lower()
    # Section labels from Camara's directory
    if name in ("tabla semanal", "mesa directiva"):
        return True
    return _source_kind(r.source_id) == "camara" and _row_completeness(r) <= 1


def _pick_best(rows: list[OfficialRow]) -> OfficialRow:
    """Pick the row that should serve as the merge base.

    Sort by (-completeness, -source_priority) so the most complete and most
    authoritative source wins.
    """
    return max(
        rows,
        key=lambda r: (
            _row_completeness(r),
            SOURCE_PRIORITY.get(_source_kind(r.source_id), 0),
        ),
    )


def _fill_from(base: OfficialRow, other: OfficialRow) -> OfficialRow:
    """Return a new OfficialRow where empty fields in `base` are filled from
    `other`. Non-empty fields in `base` win.

    Exception: when `other` is from BCN, we let its term_start_date and
    term_end_date override `base`'s even if `base`'s are set. BCN is the
    authoritative source for the current term (its listing is
    `?categ=en_ejercicio` = "currently in office"); Senado's profile pages
    list all past terms and the parser can pick the wrong one.
    """
    changes: dict = {}
    for f in (
        "photo_url", "email", "party_abbreviation", "pacto",
        "region_name", "district", "circunscripcion", "commune_slug",
        "socials", "source_url", "jurisdiction",
    ):
        if not getattr(base, f) and getattr(other, f):
            changes[f] = getattr(other, f)
    # Date fields: BCN wins if present.
    if _source_kind(other.source_id) == "bcn":
        if other.term_start_date:
            changes["term_start_date"] = other.term_start_date
        if other.term_end_date:
            changes["term_end_date"] = other.term_end_date
    else:
        if not base.term_start_date and other.term_start_date:
            changes["term_start_date"] = other.term_start_date
        if not base.term_end_date and other.term_end_date:
            changes["term_end_date"] = other.term_end_date
    return replace(base, **changes) if changes else base


def _merge_socials(a: str, b: str) -> str:
    """Union of "k=v;k=v" strings; later occurrences of the same key win."""
    out: dict[str, str] = {}
    for blob in (a or "", b or ""):
        for pair in blob.split(";"):
            if "=" in pair:
                k, v = pair.split("=", 1)
                k = k.strip()
                if k and v.strip():
                    out[k] = v.strip()
    return ";".join(f"{k}={v}" for k, v in out.items())


def merge_rows(rows: Iterable[OfficialRow]) -> list[OfficialRow]:
    """Drop empty Camara rows, then group by merge key and merge fields.

    The merged row's `source_id` is `merged:<office>:<key>` and the original
    source_ids are recorded in `notes` (in addition to whatever `notes` was
    on the base row). The merged row's `warnings` are the union of all
    contributing rows' warnings.
    """
    # Step 1: drop empty Camara rows.
    kept = [r for r in rows if not _is_empty_camara_row(r)]

    # Step 2: first pass — collect geo info by (office, name) so we can fill
    # in empty geo values from any source that has them.
    geo_by_name: dict[tuple[str, str], object] = {}
    for r in kept:
        if r.office_code in (OFFICE_DIPUTADO, OFFICE_SENADOR):
            continue  # geo handling for parliamentarians is more complex
        # For non-parliamentarian offices, the name alone is enough since
        # each (office, commune) has at most one winner.
        geo = r.district or r.circunscripcion or r.commune_slug or r.region_name or ""
        key = (r.office_code, _norm_name(r.full_name).split()[0] if _norm_name(r.full_name) else "")
        if geo and key not in geo_by_name:
            geo_by_name[key] = geo

    # For parliamentarians, build a (office, name) -> geo lookup from BOTH
    # sources so the merge key can use a unified geo.
    parl_geo: dict[tuple[str, str], object] = {}
    for r in kept:
        if r.office_code not in (OFFICE_DIPUTADO, OFFICE_SENADOR):
            continue
        geo = r.district or r.circunscripcion
        if not geo:
            continue
        # Key: (office, first+last token name)
        name_key = _person_name_key(_norm_name(r.full_name))
        k = (r.office_code, name_key)
        parl_geo.setdefault(k, geo)  # first non-empty wins

    # Step 3: group by merge key, with geo backfill from the parl_geo lookup
    groups: dict[tuple, list[OfficialRow]] = {}
    for r in kept:
        if r.office_code in (OFFICE_DIPUTADO, OFFICE_SENADOR):
            name_key = _person_name_key(_norm_name(r.full_name))
            geo = r.district or r.circunscripcion
            if not geo:
                geo = parl_geo.get((r.office_code, name_key), "")
            key = (r.office_code, name_key, geo)
        else:
            key = _merge_key(r)
        groups.setdefault(key, []).append(r)

    out: list[OfficialRow] = []
    for _key, group in groups.items():
        # Don't merge rows from the same source — that's almost always a
        # within-source duplicate (e.g. two different Concejales in the same
        # commune who happen to share first+last tokens). Cross-source merges
        # are the intended case.
        source_kinds = {_source_kind(r.source_id) for r in group}
        if len(group) == 1 or len(source_kinds) == 1:
            out.extend(group)
            continue

        base = _pick_best(group)
        # Fill from each other row in priority order
        others = sorted(
            (r for r in group if r is not base),
            key=lambda r: -SOURCE_PRIORITY.get(_source_kind(r.source_id), 0),
        )
        merged = base
        for other in others:
            merged = _fill_from(merged, other)

        # Special-case socials: union, not first-non-empty
        merged_socials = merged.socials
        for other in others:
            merged_socials = _merge_socials(merged_socials, other.socials)
        if merged_socials != merged.socials:
            merged = replace(merged, socials=merged_socials)

        # Aggregate provenance
        original_ids = sorted({r.source_id for r in group if r.source_id})
        merged_source_id = f"merged:{':'.join(original_ids)}" if len(original_ids) > 1 else original_ids[0]

        # Build notes: combine the base's notes with a "sources=..." annotation
        base_notes = base.notes or ""
        extras = []
        if len(original_ids) > 1:
            extras.append(f"sources={','.join(original_ids)}")
        new_notes = ";".join(filter(None, [base_notes] + extras)) if extras else base_notes

        # Union warnings
        all_warnings: list[str] = []
        seen_warnings: set[str] = set()
        for r in group:
            for w in r.warnings:
                if w not in seen_warnings:
                    seen_warnings.add(w)
                    all_warnings.append(w)

        out.append(replace(
            merged,
            source_id=merged_source_id,
            notes=new_notes,
            warnings=all_warnings,
        ))

    return out

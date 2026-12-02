"""Name canonicalization and slug helpers.

Sources publish Chilean names in different orderings:
- SERVEL bulletins: "APELLIDO PATERNO APELLIDO MATERNO, NOMBRES" (CSV: nombres;ap_pat;ap_mat)
- Senado / BCN: "NOMBRES APELLIDO PATERNO APELLIDO MATERNO"

We canonicalize to "NOMBRES APELLIDO PATERNO APELLIDO MATERNO" with single
spaces and a single trailing space, then slugify for stable identity keys.
"""

from __future__ import annotations

import re
import unicodedata


# Diacritic stripper used for slugs (Chilean names retain ñ in canonical form
# but slugs use ASCII per the existing project convention). Shared by the
# other scrape modules — do not add per-module copies.
def strip_accents(s: str) -> str:
    nfkd = unicodedata.normalize("NFKD", s)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def canonicalize(name: str) -> str:
    """Return the canonical "NOMBRES APELLIDO PATERNO APELLIDO MATERNO" form.

    Accepts comma-separated "AP PATERNO AP MATERNO, NOMBRES" or the standard
    order. Strips extra whitespace; does not touch accents (kept in canonical
    form, matching BCN and Senate convention).
    """
    if not name:
        return ""
    s = " ".join(name.split())
    if "," in s:
        # "AP PATERNO AP MATERNO, NOMBRES" — swap.
        apellidos_part, nombres_part = s.split(",", 1)
        s = f"{nombres_part.strip()} {apellidos_part.strip()}"
    return " ".join(s.split())


def slugify(name: str) -> str:
    """Stable identity slug: lowercased, ASCII, non-alnum replaced with hyphens.

    Used to build merge keys. e.g. "María José Pérez-Gómez" -> "maria-jose-perez-gomez".
    """
    if not name:
        return ""
    s = strip_accents(name.lower())
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-")


def senate_photo_slug(name: str) -> str:
    """Senate photo CDN slug: lowercase, hyphens, ends in -sen.

    e.g. "Pedro Araya Guerrero" -> "pedro-araya-guerrero-sen"
    """
    base = slugify(name)
    return f"{base}-sen" if base else ""


def bcn_slug(name: str) -> str:
    """BCN wiki slug: First_Middle_Paternal_Maternal with underscores, no accents.

    e.g. "Pedro Araya Guerrero" -> "Pedro_Araya_Guerrero"
    """
    s = canonicalize(name)
    return "_".join(s.split()) if s else ""

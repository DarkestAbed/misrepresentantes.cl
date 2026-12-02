"""Accent-insensitive commune search shared by the API and the HTML pages."""

from __future__ import annotations

import unicodedata

from sqlalchemy import func
from sqlalchemy.orm import Session
from sqlmodel import select

from misrepresentantes.models import Commune
from misrepresentantes.schemas import CommuneOut

# The commune table only changes when the data is reloaded, so the normalized
# index is memoized per process. Keying on (database URL, row count) keeps
# tests honest — an empty fixture and a loaded fixture never share an entry.
_index_cache: dict[tuple[str, int], list[tuple[int, str, str, str]]] = {}


def normalize_text(text: str) -> str:
    """Lowercase, accent-stripped form used for all name comparisons."""
    return "".join(
        c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)
    ).lower()


def _commune_index(session: Session) -> list[tuple[int, str, str, str]]:
    bind = session.get_bind()
    url = str(bind.engine.url)
    count = session.scalar(select(func.count()).select_from(Commune)) or 0
    cache_key = (url, count)
    if cache_key in _index_cache:
        return _index_cache[cache_key]

    rows = session.execute(select(Commune.id, Commune.name, Commune.slug).order_by(Commune.name))
    index = []
    for id_, name, slug in rows:
        index.append((id_, name, slug, normalize_text(name)))
    _index_cache[cache_key] = index
    return index


def find_communes(session: Session, q: str, limit: int = 10) -> list[CommuneOut]:
    """Return communes whose normalized name contains the normalized query."""
    normalized_q = normalize_text(q)
    return [
        CommuneOut(id=id_, name=name, slug=slug)
        for id_, name, slug, normalized_name in _commune_index(session)
        if normalized_q in normalized_name
    ][:limit]

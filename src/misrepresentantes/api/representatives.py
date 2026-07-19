"""Representative lookup endpoints."""

from __future__ import annotations

import unicodedata

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session, selectinload
from sqlmodel import select

from misrepresentantes.config import get_settings
from misrepresentantes.db import get_session
from misrepresentantes.models import Commune, Representative
from misrepresentantes.schemas import CommuneOut, PartyOut, RepresentativeOut

router = APIRouter(tags=["representatives"])


def _normalize(text: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)
    ).lower()


def _request_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    client = request.client
    return client.host if client else "unknown"


_store: dict[str, list[float]] = {}


def _rate_limit(request: Request) -> None:
    settings = get_settings()
    limit = settings.rate_limit_per_minute
    ip = _request_ip(request)
    import time

    now = time.time()
    window = _store.setdefault(ip, [])
    window[:] = [t for t in window if now - t < 60]
    if len(window) >= limit:
        raise HTTPException(status_code=429, detail="Demasiadas solicitudes. Intente más tarde.")
    window.append(now)


@router.get("/comunas", response_model=list[CommuneOut])
def search_communes(
    q: str = Query(default="", min_length=1, max_length=120),
    request: Request = None,
    session: Session = Depends(get_session),
) -> list[CommuneOut]:
    if request:
        _rate_limit(request)
    normalized_q = _normalize(q)
    rows = session.scalars(select(Commune).order_by(Commune.name)).all()
    filtered = [c for c in rows if normalized_q in _normalize(c.name)][:10]
    return [CommuneOut.model_validate(c) for c in filtered]


@router.get("/comunas/{slug}/representantes", response_model=list[RepresentativeOut])
def list_representatives_by_commune(
    slug: str,
    request: Request,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    session: Session = Depends(get_session),
) -> list[RepresentativeOut]:
    _rate_limit(request)

    commune = session.scalar(select(Commune).where(Commune.slug == slug))
    if commune is None:
        raise HTTPException(status_code=404, detail="Comuna no encontrada")

    stmt = (
        select(Representative)
        .where(Representative.commune_id == commune.id)
        .options(
            selectinload(Representative.office),
            selectinload(Representative.party),
            selectinload(Representative.terms),
            selectinload(Representative.social_accounts),
        )
        .order_by(Representative.office_id, Representative.full_name)
        .offset(offset)
        .limit(limit)
    )
    reps = session.scalars(stmt).all()

    return [_representative_out(r) for r in reps]


def _representative_out(rep: Representative) -> RepresentativeOut:
    term = rep.terms[0] if rep.terms else None
    if term is None:
        raise HTTPException(status_code=500, detail="Representante sin mandato")

    return RepresentativeOut(
        id=rep.id,  # type: ignore[arg-type]
        full_name=rep.full_name,
        email=rep.email,
        photo_url=rep.photo_url,
        jurisdiction=rep.jurisdiction,
        office=rep.office,
        party=PartyOut.model_validate(rep.party) if rep.party else None,
        term=term,
        social_accounts=rep.social_accounts,
    )

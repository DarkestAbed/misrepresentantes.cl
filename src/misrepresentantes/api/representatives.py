"""Representative lookup endpoints."""

from __future__ import annotations

import time

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from misrepresentantes.config import get_settings
from misrepresentantes.db import get_session
from misrepresentantes.lookup import commune_by_slug, representatives_for_commune
from misrepresentantes.models import Representative
from misrepresentantes.schemas import (
    CommuneOut,
    OfficeOut,
    PartyOut,
    RepresentativeOut,
    SocialOut,
    TermOut,
)
from misrepresentantes.search import find_communes

router = APIRouter(tags=["representatives"])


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
    now = time.time()
    window = _store.setdefault(ip, [])
    window[:] = [t for t in window if now - t < 60]
    if len(window) >= limit:
        raise HTTPException(
            status_code=429,
            detail="Demasiadas solicitudes. Intente más tarde.",
            headers={"Retry-After": "60"},
        )
    window.append(now)


@router.get("/comunas", response_model=list[CommuneOut])
def search_communes(
    request: Request,
    q: str = Query(default="", min_length=1, max_length=120),
    session: Session = Depends(get_session),
) -> list[CommuneOut]:
    _rate_limit(request)
    return find_communes(session, q)


@router.get("/comunas/{slug}/representantes", response_model=list[RepresentativeOut])
def list_representatives_by_commune(
    slug: str,
    request: Request,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    session: Session = Depends(get_session),
) -> list[RepresentativeOut]:
    _rate_limit(request)

    commune = commune_by_slug(session, slug)
    if commune is None:
        raise HTTPException(status_code=404, detail="Comuna no encontrada")

    reps = representatives_for_commune(session, commune, offset=offset, limit=limit)
    return [_representative_out(r) for r in reps]


def _representative_out(rep: Representative) -> RepresentativeOut:
    term = rep.terms[0] if rep.terms else None
    return RepresentativeOut(
        id=rep.id,
        full_name=rep.full_name,
        email=rep.email,
        photo_url=rep.photo_url,
        jurisdiction=rep.jurisdiction,
        office=OfficeOut.model_validate(rep.office),
        party=PartyOut.model_validate(rep.party) if rep.party else None,
        pacto=rep.pacto,
        term=TermOut.model_validate(term) if term else None,
        social_accounts=[SocialOut.model_validate(s) for s in rep.social_accounts],
        source_url=rep.source_url,
    )

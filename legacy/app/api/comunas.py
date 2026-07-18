"""Commune lookup endpoints."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_session
from app.models import Commune
from app.schemas import CommuneOut

router = APIRouter(prefix="/comunas", tags=["comunas"])


@router.get("", response_model=list[CommuneOut])
def list_comunas(
    q: Optional[str] = Query(default=None, min_length=1, max_length=80),
    limit: int = Query(default=20, ge=1, le=100),
    session: Session = Depends(get_session),
) -> list[CommuneOut]:
    stmt = select(Commune).order_by(Commune.name)
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(
            (Commune.name.ilike(like)) | (Commune.slug.ilike(like))
        )
    stmt = stmt.limit(limit)
    return [CommuneOut(id=c.id, name=c.name, slug=c.slug) for c in session.scalars(stmt).all()]

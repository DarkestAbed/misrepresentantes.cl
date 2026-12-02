"""Who represents a commune: shared by the API and the HTML pages."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import ColumnElement, or_
from sqlalchemy.orm import Session, selectinload
from sqlmodel import col, select

from misrepresentantes.models import (
    Commune,
    District,
    Province,
    Region,
    Representative,
    SenateCircumscription,
)


def commune_by_slug(session: Session, slug: str) -> Commune | None:
    return session.scalar(
        select(Commune)
        .where(Commune.slug == slug)
        .options(selectinload(Commune.province).selectinload(Province.region))  # type: ignore[arg-type]
    )


def commune_region(commune: Commune) -> Region | None:
    return commune.province.region if commune.province else None


def representatives_for_commune(
    session: Session, commune: Commune, offset: int = 0, limit: int | None = None
) -> Sequence[Representative]:
    """Everyone elected for the commune or a constituency that contains it.

    Alcalde and concejales by commune; CORE by provincial circunscripción;
    gobernador by region; diputados by district; senadores by circunscripción.
    """
    region = commune_region(commune)
    links: list[ColumnElement[bool]] = [col(Representative.commune_id) == commune.id]
    if commune.core_circumscription_id is not None:
        links.append(col(Representative.core_circumscription_id) == commune.core_circumscription_id)
    if region is not None:
        links.append(col(Representative.region_id) == region.id)
    if commune.district_id is not None:
        links.append(col(Representative.district_id) == commune.district_id)
    if commune.senate_circumscription_id is not None:
        links.append(
            col(Representative.senate_circumscription_id) == commune.senate_circumscription_id
        )

    stmt = (
        select(Representative)
        .where(or_(*links))
        .options(
            selectinload(Representative.office),  # type: ignore[arg-type]
            selectinload(Representative.party),  # type: ignore[arg-type]
            selectinload(Representative.terms),  # type: ignore[arg-type]
            selectinload(Representative.social_accounts),  # type: ignore[arg-type]
        )
        .order_by(Representative.office_id, Representative.full_name)  # type: ignore[arg-type]
        .offset(offset)
    )
    if limit is not None:
        stmt = stmt.limit(limit)
    return session.scalars(stmt).all()


def constituency_numbers(session: Session, commune: Commune) -> tuple[int | None, int | None]:
    """The commune's (diputado district, senate circunscripción) numbers."""
    district = session.get(District, commune.district_id) if commune.district_id else None
    circ = (
        session.get(SenateCircumscription, commune.senate_circumscription_id)
        if commune.senate_circumscription_id
        else None
    )
    return (district.number if district else None, circ.number if circ else None)

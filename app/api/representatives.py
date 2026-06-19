"""Representative lookup endpoints."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.session import get_session
from app.models import (
    AttendanceSummary,
    Commune,
    Fact,
    Initiative,
    Office,
    Party,
    Representative,
    RepresentativeContact,
    RollCall,
    SocialAccount,
    Vote,
    WorkSummary,
)
from app.models.base import OfficeCode, RepresentativeStatus
from app.schemas import (
    AttendanceSummaryOut,
    ContactOut,
    FactOut,
    InitiativeOut,
    OfficeOut,
    PactOut,
    PartyOut,
    RepresentativeDetail,
    RepresentativeSummary,
    SocialOut,
    VoteOut,
    WorkSummaryOut,
)

router = APIRouter(tags=["representatives"])


def _party_to_out(p: Optional[Party]) -> Optional[PartyOut]:
    if p is None:
        return None
    return PartyOut(
        name=p.name,
        abbreviation=p.abbreviation,
        color_hex=p.color_hex,
        ideology_lean=p.ideology_lean,
    )


def _office_to_out(o: Office) -> OfficeOut:
    return OfficeOut(code=o.code, display_name=o.display_name, level=o.level)


def _summary(rep: Representative) -> RepresentativeSummary:
    return RepresentativeSummary(
        id=rep.id,  # type: ignore[arg-type]
        full_name=rep.full_name,
        office=_office_to_out(rep.office),
        party=_party_to_out(rep.party),
        period_start=rep.period_start,
        period_end=rep.period_end,
        status=rep.status,
    )


@router.get("/comunas/{slug}/representatives", response_model=list[RepresentativeSummary])
def list_by_commune(
    slug: str,
    office: Optional[OfficeCode] = Query(default=None),
    session: Session = Depends(get_session),
) -> list[RepresentativeSummary]:
    commune = session.scalar(select(Commune).where(Commune.slug == slug))
    if commune is None:
        raise HTTPException(status_code=404, detail="Comuna no encontrada")

    stmt = (
        select(Representative)
        .where(Representative.commune_id == commune.id)
        .options(selectinload(Representative.office), selectinload(Representative.party))
        .order_by(Representative.office_id, Representative.full_name)
    )
    if office is not None:
        stmt = stmt.join(Office, Office.id == Representative.office_id).where(Office.code == office)
    reps = session.scalars(stmt).all()
    return [_summary(r) for r in reps]


@router.get("/representatives/{rep_id}", response_model=RepresentativeDetail)
def get_representative(rep_id: int, session: Session = Depends(get_session)) -> RepresentativeDetail:
    stmt = (
        select(Representative)
        .where(Representative.id == rep_id)
        .options(
            selectinload(Representative.office),
            selectinload(Representative.party),
            selectinload(Representative.pact),
            selectinload(Representative.contacts),
            selectinload(Representative.social_accounts),
        )
    )
    rep = session.scalar(stmt)
    if rep is None:
        raise HTTPException(status_code=404, detail="Representante no encontrado")

    base = _summary(rep).model_dump()
    base.update(
        rut=rep.rut,
        pact=PactOut(name=rep.pact.name, election_year=rep.pact.election_year) if rep.pact else None,
        photo_url=rep.photo_url,
        bio_summary=rep.bio_summary,
        term_number=rep.term_number,
        contacts=[
            ContactOut(kind=c.kind, value=c.value, is_verified=c.is_verified) for c in rep.contacts
        ],
        social_accounts=[
            SocialOut(platform=s.platform, handle=s.handle, url=s.url) for s in rep.social_accounts
        ],
    )
    return RepresentativeDetail(**base)


@router.get("/representatives/{rep_id}/votes", response_model=list[VoteOut])
def get_representative_votes(rep_id: int, session: Session = Depends(get_session)) -> list[VoteOut]:
    if session.get(Representative, rep_id) is None:
        raise HTTPException(status_code=404, detail="Representante no encontrado")
    stmt = (
        select(Vote, RollCall)
        .join(RollCall, RollCall.id == Vote.roll_call_id)
        .where(Vote.representative_id == rep_id)
        .order_by(RollCall.date.desc())
    )
    out: list[VoteOut] = []
    for vote, roll in session.execute(stmt).all():
        out.append(
            VoteOut(
                roll_call_id=roll.id,  # type: ignore[arg-type]
                roll_call_title=roll.title,
                roll_call_date=roll.date,
                roll_call_chamber=roll.chamber,
                position=vote.position,
            )
        )
    return out


@router.get("/representatives/{rep_id}/initiatives", response_model=list[InitiativeOut])
def get_representative_initiatives(
    rep_id: int, session: Session = Depends(get_session)
) -> list[InitiativeOut]:
    if session.get(Representative, rep_id) is None:
        raise HTTPException(status_code=404, detail="Representante no encontrado")
    rows = session.scalars(
        select(Initiative).where(Initiative.representative_id == rep_id).order_by(Initiative.filed_at.desc())
    ).all()
    return [
        InitiativeOut(
            id=i.id,  # type: ignore[arg-type]
            kind=i.kind,
            title=i.title,
            summary=i.summary,
            filed_at=i.filed_at,
            status=i.status,
            url=i.url,
        )
        for i in rows
    ]


@router.get("/representatives/{rep_id}/attendance", response_model=list[AttendanceSummaryOut])
def get_representative_attendance(
    rep_id: int, session: Session = Depends(get_session)
) -> list[AttendanceSummaryOut]:
    if session.get(Representative, rep_id) is None:
        raise HTTPException(status_code=404, detail="Representante no encontrado")
    rows = session.scalars(
        select(AttendanceSummary)
        .where(AttendanceSummary.representative_id == rep_id)
        .order_by(AttendanceSummary.period.desc())
    ).all()
    return [
        AttendanceSummaryOut(
            period=r.period,
            total_sessions=r.total_sessions,
            attended=r.attended,
            justified_absence=r.justified_absence,
            unjustified_absence=r.unjustified_absence,
        )
        for r in rows
    ]


@router.get("/representatives/{rep_id}/summary", response_model=list[WorkSummaryOut])
def get_representative_summary(
    rep_id: int, session: Session = Depends(get_session)
) -> list[WorkSummaryOut]:
    if session.get(Representative, rep_id) is None:
        raise HTTPException(status_code=404, detail="Representante no encontrado")
    rows = session.scalars(
        select(WorkSummary).where(WorkSummary.representative_id == rep_id)
    ).all()
    return [
        WorkSummaryOut(period=r.period, theme=r.theme, text=r.text) for r in rows
    ]


@router.get("/representatives/{rep_id}/facts", response_model=list[FactOut])
def get_representative_facts(rep_id: int, session: Session = Depends(get_session)) -> list[FactOut]:
    if session.get(Representative, rep_id) is None:
        raise HTTPException(status_code=404, detail="Representante no encontrado")
    rows = session.scalars(select(Fact).where(Fact.representative_id == rep_id)).all()
    return [FactOut(claim=r.claim, source_url=r.source_url, verified=r.verified) for r in rows]

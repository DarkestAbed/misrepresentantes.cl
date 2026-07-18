"""Shared Pydantic schemas for the JSON API."""
from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel

from app.models.base import (
    Chamber,
    ContactKind,
    InitiativeKind,
    OfficeCode,
    OfficeLevel,
    RepresentativeStatus,
    SocialPlatform,
    VotePosition,
    WorkTheme,
)


class CommuneOut(BaseModel):
    id: int
    name: str
    slug: str


class ContactOut(BaseModel):
    kind: ContactKind
    value: str
    is_verified: bool


class SocialOut(BaseModel):
    platform: SocialPlatform
    handle: str
    url: str


class OfficeOut(BaseModel):
    code: OfficeCode
    display_name: str
    level: OfficeLevel


class PartyOut(BaseModel):
    name: str
    abbreviation: str
    color_hex: str
    ideology_lean: str


class PactOut(BaseModel):
    name: str
    election_year: int


class RepresentativeSummary(BaseModel):
    id: int
    full_name: str
    office: OfficeOut
    party: Optional[PartyOut] = None
    period_start: date
    period_end: Optional[date] = None
    status: RepresentativeStatus


class RepresentativeDetail(RepresentativeSummary):
    rut: Optional[str] = None
    pact: Optional[PactOut] = None
    photo_url: Optional[str] = None
    bio_summary: Optional[str] = None
    term_number: int
    contacts: list[ContactOut]
    social_accounts: list[SocialOut]


class VoteOut(BaseModel):
    roll_call_id: int
    roll_call_title: str
    roll_call_date: date
    roll_call_chamber: Chamber
    position: VotePosition


class InitiativeOut(BaseModel):
    id: int
    kind: InitiativeKind
    title: str
    summary: str
    filed_at: date
    status: str
    url: Optional[str] = None


class AttendanceSummaryOut(BaseModel):
    period: str
    total_sessions: int
    attended: int
    justified_absence: int
    unjustified_absence: int


class WorkSummaryOut(BaseModel):
    period: str
    theme: WorkTheme
    text: str


class FactOut(BaseModel):
    claim: str
    source_url: Optional[str] = None
    verified: bool


class HealthOut(BaseModel):
    status: str
    db: str
    now: datetime

"""Pydantic response schemas."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict


class PartyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    abbreviation: str
    color_hex: str | None = None
    spectrum: str | None = None


class OfficeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    name: str
    level: str


class TermOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    start_date: date
    end_date: date


class SocialOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    platform: str
    url: str


class RepresentativeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str | None = None
    photo_url: str | None = None
    jurisdiction: str | None = None
    office: OfficeOut
    party: PartyOut | None = None
    pacto: str | None = None
    term: TermOut | None = None
    social_accounts: list[SocialOut]
    source_url: str | None = None


class CommuneOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str


class HealthOut(BaseModel):
    status: str
    data_version: str | None = None
    detail: str | None = None

"""SQLModel definitions for Mis Representantes."""

from datetime import date
from typing import Optional

from sqlalchemy import Column, Date
from sqlmodel import Field, Relationship, SQLModel


class Region(SQLModel, table=True):
    __tablename__ = "regions"

    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(max_length=120, index=True)
    roman_numeral: str = Field(max_length=8, unique=True, index=True)

    provinces: list["Province"] = Relationship(back_populates="region")


class Province(SQLModel, table=True):
    __tablename__ = "provinces"

    id: int | None = Field(default=None, primary_key=True)
    region_id: int = Field(foreign_key="regions.id", nullable=False, index=True)
    name: str = Field(max_length=120, index=True)

    region: "Region" = Relationship(back_populates="provinces")
    communes: list["Commune"] = Relationship(back_populates="province")


class Commune(SQLModel, table=True):
    __tablename__ = "communes"

    id: int | None = Field(default=None, primary_key=True)
    province_id: int = Field(foreign_key="provinces.id", nullable=False, index=True)
    name: str = Field(max_length=120, index=True)
    slug: str = Field(max_length=120, unique=True, index=True)

    province: "Province" = Relationship(back_populates="communes")
    representatives: list["Representative"] = Relationship(back_populates="commune")


class Office(SQLModel, table=True):
    __tablename__ = "offices"

    id: int | None = Field(default=None, primary_key=True)
    code: str = Field(max_length=40, unique=True, index=True)
    name: str = Field(max_length=120)
    level: str = Field(max_length=40)

    representatives: list["Representative"] = Relationship(back_populates="office")


class Party(SQLModel, table=True):
    __tablename__ = "parties"

    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(max_length=120, unique=True, index=True)
    abbreviation: str = Field(max_length=20, unique=True, index=True)
    color_hex: str | None = Field(default=None, max_length=7)
    spectrum: str | None = Field(default=None, max_length=40, index=True)

    representatives: list["Representative"] = Relationship(back_populates="party")


class Representative(SQLModel, table=True):
    __tablename__ = "representatives"

    id: int | None = Field(default=None, primary_key=True)
    full_name: str = Field(max_length=200, index=True)
    email: str = Field(max_length=200, unique=True, index=True)
    photo_url: str | None = Field(default=None, max_length=500)
    jurisdiction: str | None = Field(default=None, max_length=120)

    commune_id: int = Field(foreign_key="communes.id", nullable=False, index=True)
    office_id: int = Field(foreign_key="offices.id", nullable=False, index=True)
    party_id: int | None = Field(default=None, foreign_key="parties.id", index=True)

    commune: "Commune" = Relationship(back_populates="representatives")
    office: "Office" = Relationship(back_populates="representatives")
    party: Optional["Party"] = Relationship(back_populates="representatives")
    terms: list["Term"] = Relationship(back_populates="representative")
    social_accounts: list["SocialAccount"] = Relationship(back_populates="representative")


class Term(SQLModel, table=True):
    __tablename__ = "terms"

    id: int | None = Field(default=None, primary_key=True)
    representative_id: int = Field(foreign_key="representatives.id", nullable=False, index=True)
    start_date: date = Field(sa_column=Column(Date))
    end_date: date = Field(sa_column=Column(Date))

    representative: "Representative" = Relationship(back_populates="terms")


class SocialAccount(SQLModel, table=True):
    __tablename__ = "social_accounts"

    id: int | None = Field(default=None, primary_key=True)
    representative_id: int = Field(foreign_key="representatives.id", nullable=False, index=True)
    platform: str = Field(max_length=40)
    url: str = Field(max_length=500)

    representative: "Representative" = Relationship(back_populates="social_accounts")


class SeedRun(SQLModel, table=True):
    __tablename__ = "seed_runs"

    id: int | None = Field(default=None, primary_key=True)
    version: str = Field(max_length=20, index=True)
    completed_at: str = Field(max_length=30)

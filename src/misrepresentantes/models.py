"""SQLModel definitions for Mis Representantes."""

from datetime import date
from typing import Optional

from sqlalchemy import Column, Date, UniqueConstraint
from sqlmodel import Field, Relationship, SQLModel


class Region(SQLModel, table=True):
    __tablename__ = "regions"

    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(max_length=120, index=True)
    roman_numeral: str = Field(max_length=8, unique=True, index=True)
    # North-to-south position (1 = Arica y Parinacota).
    sort_order: int = Field(default=0, index=True)

    provinces: list["Province"] = Relationship(back_populates="region")


class District(SQLModel, table=True):
    """Electoral district for the Cámara de Diputadas y Diputados (1-28)."""

    __tablename__ = "districts"

    id: int | None = Field(default=None, primary_key=True)
    number: int = Field(unique=True, index=True)


class SenateCircumscription(SQLModel, table=True):
    """Senate circunscripción (1-16, one per region since the 2015 reform)."""

    __tablename__ = "senate_circumscriptions"

    id: int | None = Field(default=None, primary_key=True)
    number: int = Field(unique=True, index=True)
    region_id: int = Field(foreign_key="regions.id", nullable=False, index=True)


class CoreCircumscription(SQLModel, table=True):
    """Provincial circunscripción electing consejeros regionales (CORE)."""

    __tablename__ = "core_circumscriptions"
    __table_args__ = (UniqueConstraint("region_id", "name"),)

    id: int | None = Field(default=None, primary_key=True)
    region_id: int = Field(foreign_key="regions.id", nullable=False, index=True)
    name: str = Field(max_length=120)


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
    # INE's Código Único Territorial.
    cut: str | None = Field(default=None, max_length=8, unique=True, index=True)
    district_id: int | None = Field(default=None, foreign_key="districts.id", index=True)
    senate_circumscription_id: int | None = Field(
        default=None, foreign_key="senate_circumscriptions.id", index=True
    )
    core_circumscription_id: int | None = Field(
        default=None, foreign_key="core_circumscriptions.id", index=True
    )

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
    """An elected official.

    Exactly one geographic link is set, matching the office's constituency:
    commune (alcalde, concejal), core_circumscription (CORE), region
    (gobernador), district (diputado) or senate_circumscription (senador).
    """

    __tablename__ = "representatives"

    id: int | None = Field(default=None, primary_key=True)
    full_name: str = Field(max_length=200, index=True)
    email: str | None = Field(default=None, max_length=200, index=True)
    photo_url: str | None = Field(default=None, max_length=500)
    jurisdiction: str | None = Field(default=None, max_length=200)
    pacto: str | None = Field(default=None, max_length=200)
    source_url: str | None = Field(default=None, max_length=500)
    # Stable id from the scraper (e.g. "bcn:Jorge_Díaz_Ibarra").
    source_id: str | None = Field(default=None, max_length=300, unique=True, index=True)

    commune_id: int | None = Field(default=None, foreign_key="communes.id", index=True)
    region_id: int | None = Field(default=None, foreign_key="regions.id", index=True)
    district_id: int | None = Field(default=None, foreign_key="districts.id", index=True)
    senate_circumscription_id: int | None = Field(
        default=None, foreign_key="senate_circumscriptions.id", index=True
    )
    core_circumscription_id: int | None = Field(
        default=None, foreign_key="core_circumscriptions.id", index=True
    )
    office_id: int = Field(foreign_key="offices.id", nullable=False, index=True)
    party_id: int | None = Field(default=None, foreign_key="parties.id", index=True)

    commune: Optional["Commune"] = Relationship(back_populates="representatives")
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


class DataRelease(SQLModel, table=True):
    """One row per load of the published dataset into this database."""

    __tablename__ = "data_releases"

    id: int | None = Field(default=None, primary_key=True)
    # Hash of the loader's input files: same inputs, same version.
    version: str = Field(max_length=20, index=True)
    loaded_at: str = Field(max_length=30)
    # Date the officials snapshot was scraped (ISO date).
    source_date: str | None = Field(default=None, max_length=10)

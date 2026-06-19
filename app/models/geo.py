"""Geography tables: Region, Province, Commune."""

from typing import Optional

from sqlmodel import Field, Relationship, SQLModel

from app.models.base import TimestampMixin


class Region(TimestampMixin, table=True):
    __tablename__ = "regions"

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(max_length=120, unique=True, index=True)
    roman_numeral: str = Field(max_length=8, unique=True, index=True)

    provinces: list["Province"] = Relationship(back_populates="region")


class Province(TimestampMixin, table=True):
    __tablename__ = "provinces"

    id: Optional[int] = Field(default=None, primary_key=True)
    region_id: int = Field(foreign_key="regions.id", nullable=False, index=True)
    name: str = Field(max_length=120, index=True)

    region: "Region" = Relationship(back_populates="provinces")
    communes: list["Commune"] = Relationship(back_populates="province")


class Commune(TimestampMixin, table=True):
    __tablename__ = "communes"

    id: Optional[int] = Field(default=None, primary_key=True)
    province_id: int = Field(foreign_key="provinces.id", nullable=False, index=True)
    name: str = Field(max_length=120, index=True)
    slug: str = Field(max_length=120, unique=True, index=True)

    province: "Province" = Relationship(back_populates="communes")
    representatives: list["Representative"] = Relationship(back_populates="commune")

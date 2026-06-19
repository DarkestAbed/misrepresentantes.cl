"""Party and Pact tables."""

from typing import Optional

from sqlmodel import Field, Relationship, SQLModel

from app.models.base import TimestampMixin


class Party(TimestampMixin, table=True):
    __tablename__ = "parties"

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(max_length=120, unique=True, index=True)
    abbreviation: str = Field(max_length=16, unique=True, index=True)
    color_hex: str = Field(max_length=7)
    ideology_lean: str = Field(max_length=64)

    representatives: list["Representative"] = Relationship(back_populates="party")


class Pact(TimestampMixin, table=True):
    __tablename__ = "pacts"

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(max_length=120, unique=True, index=True)
    election_year: int = Field(index=True)

    representatives: list["Representative"] = Relationship(back_populates="pact")

"""Office (DIPUTADO, SENADOR, …) table."""

from typing import Optional

from sqlmodel import Field, Relationship, SQLModel

from app.models.base import OfficeCode, OfficeLevel, TimestampMixin


class Office(TimestampMixin, table=True):
    __tablename__ = "offices"

    id: Optional[int] = Field(default=None, primary_key=True)
    code: OfficeCode = Field(unique=True, index=True)
    display_name: str = Field(max_length=120)
    level: OfficeLevel

    representatives: list["Representative"] = Relationship(back_populates="office")

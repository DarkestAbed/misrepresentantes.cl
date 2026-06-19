"""Legislative initiatives / projects filed by representatives."""

from datetime import date
from typing import Optional

from sqlmodel import Field, Relationship, SQLModel

from app.models.base import InitiativeKind, TimestampMixin


class Initiative(TimestampMixin, table=True):
    __tablename__ = "initiatives"

    id: Optional[int] = Field(default=None, primary_key=True)
    representative_id: int = Field(foreign_key="representatives.id", nullable=False, index=True)
    kind: InitiativeKind
    title: str = Field(max_length=300)
    summary: str = Field(max_length=2000)
    filed_at: date
    status: str = Field(max_length=80)
    url: Optional[str] = Field(default=None, max_length=500)

    representative: "Representative" = Relationship(back_populates="initiatives")

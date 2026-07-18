"""Work summaries and facts attached to a representative."""

from typing import Optional

from sqlmodel import Field, Relationship, SQLModel

from app.models.base import TimestampMixin, WorkTheme


class WorkSummary(TimestampMixin, table=True):
    __tablename__ = "work_summaries"

    id: Optional[int] = Field(default=None, primary_key=True)
    representative_id: int = Field(foreign_key="representatives.id", nullable=False, index=True)
    period: str = Field(max_length=16)
    theme: WorkTheme
    text: str = Field(max_length=4000)

    representative: "Representative" = Relationship(back_populates="work_summaries")


class Fact(TimestampMixin, table=True):
    __tablename__ = "facts"

    id: Optional[int] = Field(default=None, primary_key=True)
    representative_id: int = Field(foreign_key="representatives.id", nullable=False, index=True)
    claim: str = Field(max_length=1000)
    source_url: Optional[str] = Field(default=None, max_length=500)
    verified: bool = Field(default=False)

    representative: "Representative" = Relationship(back_populates="facts")

"""The central entity: a person holding an elected office in a commune."""

from datetime import date
from typing import Optional

from sqlmodel import Field, Relationship, SQLModel

from app.models.base import RepresentativeStatus, TimestampMixin


class Representative(TimestampMixin, table=True):
    __tablename__ = "representatives"

    id: Optional[int] = Field(default=None, primary_key=True)
    full_name: str = Field(max_length=200, index=True)
    rut: Optional[str] = Field(default=None, max_length=16, index=True)

    commune_id: int = Field(foreign_key="communes.id", nullable=False, index=True)
    office_id: int = Field(foreign_key="offices.id", nullable=False, index=True)
    party_id: Optional[int] = Field(default=None, foreign_key="parties.id", index=True)
    pact_id: Optional[int] = Field(default=None, foreign_key="pacts.id")

    period_start: date
    period_end: Optional[date] = Field(default=None, index=True)
    term_number: int = Field(default=1)

    photo_url: Optional[str] = Field(default=None, max_length=500)
    bio_summary: Optional[str] = Field(default=None, max_length=2000)
    status: RepresentativeStatus = RepresentativeStatus.EN_EJERCICIO

    commune: "Commune" = Relationship(back_populates="representatives")
    office: "Office" = Relationship(back_populates="representatives")
    party: Optional["Party"] = Relationship(back_populates="representatives")
    pact: Optional["Pact"] = Relationship(back_populates="representatives")

    contacts: list["RepresentativeContact"] = Relationship(back_populates="representative")
    social_accounts: list["SocialAccount"] = Relationship(back_populates="representative")
    votes: list["Vote"] = Relationship(back_populates="representative")
    attendance_sessions: list["AttendanceSession"] = Relationship(back_populates="representative")
    attendance_summaries: list["AttendanceSummary"] = Relationship(back_populates="representative")
    initiatives: list["Initiative"] = Relationship(back_populates="representative")
    work_summaries: list["WorkSummary"] = Relationship(back_populates="representative")
    facts: list["Fact"] = Relationship(back_populates="representative")

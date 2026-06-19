"""Attendance records and per-period summaries."""

from datetime import date
from typing import Optional

from sqlmodel import Field, Relationship, SQLModel

from app.models.base import Chamber, TimestampMixin


class AttendanceSession(TimestampMixin, table=True):
    __tablename__ = "attendance_sessions"

    id: Optional[int] = Field(default=None, primary_key=True)
    representative_id: int = Field(foreign_key="representatives.id", nullable=False, index=True)
    chamber: Chamber
    date: date
    present: bool
    justified_absence: bool = Field(default=False)

    representative: "Representative" = Relationship(back_populates="attendance_sessions")


class AttendanceSummary(TimestampMixin, table=True):
    __tablename__ = "attendance_summaries"

    id: Optional[int] = Field(default=None, primary_key=True)
    representative_id: int = Field(foreign_key="representatives.id", nullable=False, index=True)
    period: str = Field(max_length=16)
    total_sessions: int = Field(default=0)
    attended: int = Field(default=0)
    justified_absence: int = Field(default=0)
    unjustified_absence: int = Field(default=0)

    representative: "Representative" = Relationship(back_populates="attendance_summaries")

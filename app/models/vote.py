"""Roll calls (votaciones) and individual votes."""

from datetime import date
from typing import Optional

from sqlmodel import Field, Relationship, SQLModel

from app.models.base import Chamber, VotePosition, TimestampMixin


class RollCall(TimestampMixin, table=True):
    __tablename__ = "roll_calls"

    id: Optional[int] = Field(default=None, primary_key=True)
    chamber: Chamber
    date: date
    title: str = Field(max_length=300)
    matter: str = Field(max_length=500)
    result: str = Field(max_length=200)

    votes: list["Vote"] = Relationship(back_populates="roll_call")


class Vote(TimestampMixin, table=True):
    __tablename__ = "votes"

    id: Optional[int] = Field(default=None, primary_key=True)
    roll_call_id: int = Field(foreign_key="roll_calls.id", nullable=False, index=True)
    representative_id: int = Field(foreign_key="representatives.id", nullable=False, index=True)
    position: VotePosition

    roll_call: "RollCall" = Relationship(back_populates="votes")
    representative: "Representative" = Relationship(back_populates="votes")

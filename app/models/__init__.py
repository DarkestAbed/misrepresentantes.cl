"""Aggregate re-exports so Alembic and SQLModel.metadata can pick up every table."""
from sqlmodel import SQLModel

from app.models.attendance import AttendanceSession, AttendanceSummary
from app.models.base import (
    Chamber,
    ContactKind,
    InitiativeKind,
    OfficeCode,
    OfficeLevel,
    RepresentativeStatus,
    SocialPlatform,
    VotePosition,
    WorkTheme,
)
from app.models.contact import RepresentativeContact, SocialAccount
from app.models.geo import Commune, Province, Region
from app.models.initiative import Initiative
from app.models.office import Office
from app.models.party import Pact, Party
from app.models.person import Representative
from app.models.seed_run import SeedRun
from app.models.summary import Fact, WorkSummary
from app.models.vote import RollCall, Vote

__all__ = [
    "AttendanceSession",
    "AttendanceSummary",
    "Chamber",
    "Commune",
    "ContactKind",
    "Fact",
    "Initiative",
    "InitiativeKind",
    "Office",
    "OfficeCode",
    "OfficeLevel",
    "Pact",
    "Party",
    "Province",
    "Region",
    "Representative",
    "RepresentativeContact",
    "RepresentativeStatus",
    "RollCall",
    "SQLModel",
    "SeedRun",
    "SocialAccount",
    "SocialPlatform",
    "Vote",
    "VotePosition",
    "WorkSummary",
    "WorkTheme",
]

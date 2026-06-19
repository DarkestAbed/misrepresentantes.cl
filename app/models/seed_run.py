"""Seed bookkeeping: tracks completed seed runs for idempotency."""

from datetime import datetime
from typing import Optional

from sqlalchemy import JSON
from sqlmodel import Field, SQLModel


class SeedRun(SQLModel, table=True):
    __tablename__ = "seed_runs"

    id: Optional[int] = Field(default=None, primary_key=True)
    version: str = Field(max_length=32, unique=True, index=True)
    completed_at: datetime
    count_by_table: dict = Field(default_factory=dict, sa_type=JSON)

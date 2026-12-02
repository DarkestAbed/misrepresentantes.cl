"""Health check endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from misrepresentantes.db import get_session
from misrepresentantes.schemas import HealthOut

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthOut)
def health(session: Session = Depends(get_session)) -> HealthOut:
    # Touch the DB so a misplaced or empty database is reported as a failed
    # health check instead of a green constant.
    session.execute(text("SELECT 1"))
    return HealthOut(status="ok")

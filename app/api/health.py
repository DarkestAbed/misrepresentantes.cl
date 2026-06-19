"""Liveness and readiness endpoints."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.session import get_session
from app.schemas import HealthOut

router = APIRouter(tags=["health"])


@router.get("/healthz", response_model=HealthOut)
def healthz() -> HealthOut:
    return HealthOut(status="ok", db="not-checked", now=datetime.now(timezone.utc))


@router.get("/readyz", response_model=HealthOut)
def readyz(session: Session = Depends(get_session)) -> HealthOut:
    session.execute(text("SELECT 1"))
    return HealthOut(status="ok", db="ok", now=datetime.now(timezone.utc))

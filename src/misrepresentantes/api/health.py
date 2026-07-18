"""Health check endpoint."""

from __future__ import annotations

from fastapi import APIRouter

from misrepresentantes.schemas import HealthOut

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthOut)
def health() -> HealthOut:
    return HealthOut(status="ok")

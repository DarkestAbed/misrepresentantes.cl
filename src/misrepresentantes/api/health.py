"""Health check endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlmodel import Session

from misrepresentantes.db import get_session
from misrepresentantes.ingest.verify import expected_data_version, release_problem
from misrepresentantes.schemas import HealthOut

router = APIRouter(tags=["health"])


@router.get(
    "/health",
    response_model=HealthOut,
    response_model_exclude_none=True,
    responses={503: {"model": HealthOut}},
)
def health(session: Session = Depends(get_session)) -> HealthOut | JSONResponse:
    # Healthy only when the DB serves the dataset this code ships with, so a
    # deploy with an empty, misplaced or stale database never takes traffic.
    problem = release_problem(session)
    if problem is not None:
        return JSONResponse(
            status_code=503,
            content=HealthOut(status="error", detail=problem).model_dump(exclude_none=True),
        )
    return HealthOut(status="ok", data_version=expected_data_version())

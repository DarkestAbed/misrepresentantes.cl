"""FastAPI + FastHTML application factory."""

from __future__ import annotations

from fastapi import FastAPI

from misrepresentantes.api.health import router as health_router
from misrepresentantes.api.representatives import router as representatives_router
from misrepresentantes.pages import home


def create_app() -> FastAPI:
    app = FastAPI(
        title="Mis Representantes",
        description="Plataforma informativa de representantes electos en Chile",
        version="0.1.0",
        docs_url="/docs",
        openapi_url="/openapi.json",
    )

    app.include_router(health_router)
    app.include_router(representatives_router, prefix="/api")
    app.include_router(home.router)

    return app


app = create_app()

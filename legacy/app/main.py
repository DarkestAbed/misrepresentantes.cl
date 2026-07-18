"""FastAPI + FastHTML app factory."""
from __future__ import annotations

from typing import Any

from fastapi import FastAPI

from app.api.comunas import router as comunas_router
from app.api.health import router as health_router
from app.api.representatives import router as representatives_router
from app.pages import dashboard, detail, home


def create_app() -> Any:
    app = FastAPI(title="misrepresentantes.cl", docs_url="/docs", openapi_url="/openapi.json")

    app.include_router(health_router)
    app.include_router(comunas_router, prefix="/api")
    app.include_router(representatives_router, prefix="/api")

    home.register(app)
    dashboard.register(app)
    detail.register(app)

    return app


app = create_app()

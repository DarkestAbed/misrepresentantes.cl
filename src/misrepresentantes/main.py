"""FastAPI + FastHTML application factory."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from fastapi import FastAPI
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from misrepresentantes.api.health import router as health_router
from misrepresentantes.api.representatives import router as representatives_router
from misrepresentantes.config import Env, Settings, get_settings
from misrepresentantes.pages import home


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        return response


def create_app(settings: Settings | None = None) -> FastAPI:
    s = settings or get_settings()
    is_production = s.env == Env.PRODUCTION

    app = FastAPI(
        title="Mis Representantes",
        description="Plataforma informativa de representantes electos en Chile",
        version="0.1.0",
        docs_url=None if is_production else "/docs",
        openapi_url=None if is_production else "/openapi.json",
    )

    app.add_middleware(SecurityHeadersMiddleware)

    if is_production:
        app.add_middleware(
            TrustedHostMiddleware,
            allowed_hosts=[
                "misrepresentantes.cl",
                "*.misrepresentantes.cl",
                "*.railway.app",
                "*.up.railway.app",
                "healthcheck.railway.app",
            ],
        )

    app.include_router(health_router)
    app.include_router(representatives_router, prefix="/api")
    app.include_router(home.router)

    return app


app = create_app()

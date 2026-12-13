"""Criação da aplicação FastAPI.

Para rodar: ``uvicorn falltrack.api.app_factory:create_app --factory``.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import APIRouter, FastAPI
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.staticfiles import StaticFiles

from .. import __version__
from ..bootstrap import Container, build_container
from ..config import Settings
from ..logging_setup import configure_logging
from .deps import RateLimits
from .errors import install_error_handlers
from .middleware import RequestContextMiddleware, SecurityHeadersMiddleware
from .rate_limit import SlidingWindowRateLimiter
from .v1 import routes_analyses, routes_jobs, routes_system, routes_videos
from .v1.schemas import API_PREFIX

logger = logging.getLogger(__name__)

DOCS_URL = "/api/docs"
SECONDS_PER_MINUTE = 60.0


async def _cleanup_loop(container: Container) -> None:
    interval = container.settings.cleanup_interval_minutes * SECONDS_PER_MINUTE
    while True:
        try:
            await run_in_threadpool(container.cleanup)
        except Exception:
            logger.exception("cleanup_failed")
        await asyncio.sleep(interval)


def _api_router() -> APIRouter:
    router = APIRouter(prefix=API_PREFIX)
    for module in (routes_system, routes_videos, routes_jobs, routes_analyses):
        router.include_router(module.router)
    return router


def _mount_frontend(app: FastAPI, dist: Path) -> None:
    """Serve a interface compilada pelo mesmo processo (modo de produção local)."""
    if (dist / "index.html").is_file():
        app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")


def create_app(settings: Settings | None = None) -> FastAPI:
    """Cria a aplicação com as configurações dadas (ou lidas do ambiente)."""
    settings = settings or Settings()
    configure_logging(settings.log_level, settings.log_json)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        container = await run_in_threadpool(build_container, settings)
        app.state.container = container
        await run_in_threadpool(container.recover)
        cleanup = asyncio.create_task(_cleanup_loop(container))
        logger.info("server_started", extra={"host": settings.host, "port": settings.port})
        try:
            yield
        finally:
            cleanup.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await cleanup
            container.shutdown()

    docs_url = DOCS_URL if settings.is_development else None
    app = FastAPI(
        title="FallTrack API",
        version=__version__,
        lifespan=lifespan,
        docs_url=docs_url,
        redoc_url=None,
        openapi_url=f"{API_PREFIX}/openapi.json",
    )
    app.state.rate_limits = RateLimits(
        uploads=SlidingWindowRateLimiter(settings.rate_limit_uploads_per_minute),
        jobs=SlidingWindowRateLimiter(settings.rate_limit_jobs_per_minute),
        previews=SlidingWindowRateLimiter(settings.rate_limit_previews_per_minute),
    )
    install_error_handlers(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "X-Filename"],
        expose_headers=["X-Request-ID"],
    )
    # Defesa contra DNS rebinding: só aceita requisições endereçadas aos hosts locais.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts)
    app.add_middleware(SecurityHeadersMiddleware, docs_prefix=docs_url)
    app.add_middleware(RequestContextMiddleware)
    app.include_router(_api_router())
    _mount_frontend(app, settings.frontend_dist)
    return app

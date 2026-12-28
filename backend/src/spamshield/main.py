"""API entry point. Start it with `uvicorn spamshield.main:app`."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI

from spamshield import __version__
from spamshield.core.config import get_settings
from spamshield.core.http import DOCS_PATH, install_http_behaviour
from spamshield.core.logging import configure_logging
from spamshield.core.responses import ErrorEnvelope
from spamshield.detection.legacy import LegacyTextAnalyzer
from spamshield.detection.router import build_router as build_detection_router
from spamshield.system import service as system
from spamshield.system.router import build_router as build_system_router


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings)
    analyzer = LegacyTextAnalyzer(settings.model_path)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        analyzer.check()  # load the model now, so that the first request does not wait for it
        yield

    app = FastAPI(
        title="SpamShield AI",
        version=__version__,
        docs_url=DOCS_PATH if settings.docs_enabled else None,
        redoc_url=None,
        lifespan=lifespan,
        openapi_url="/api/openapi.json" if settings.docs_enabled else None,
        responses={422: {"model": ErrorEnvelope}, 500: {"model": ErrorEnvelope}},
    )
    install_http_behaviour(app, settings)

    v1 = APIRouter(prefix="/api/v1")
    v1.include_router(
        build_system_router([system.check_database, system.check_redis, system.check_worker, analyzer.check])
    )
    v1.include_router(build_detection_router(analyzer))
    app.include_router(v1)
    return app


app = create_app()

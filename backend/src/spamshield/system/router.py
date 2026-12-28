"""Endpoints for monitoring the service."""

from __future__ import annotations

from collections.abc import Sequence

from fastapi import APIRouter, Response
from pydantic import BaseModel

from spamshield import __version__
from spamshield.core.health import Component, ComponentCheck, ServiceStatus, summarise
from spamshield.core.responses import Envelope, ok


class Health(BaseModel):
    status: ServiceStatus
    version: str


class Readiness(Health):
    components: list[Component]


def build_router(checks: Sequence[ComponentCheck]) -> APIRouter:
    router = APIRouter(prefix="/system", tags=["System"])

    @router.get("/health")
    def health() -> Envelope[Health]:
        """Report that the process is running. Checks nothing else."""
        return ok(Health(status=ServiceStatus.OK, version=__version__))

    @router.get("/ready", responses={503: {"model": Envelope[Readiness]}})
    def ready(response: Response) -> Envelope[Readiness]:
        """Check each dependency. Returns 503 when a required one is unavailable."""
        components = [check() for check in checks]
        status = summarise(components)
        if status is ServiceStatus.UNAVAILABLE:
            response.status_code = 503
        return ok(Readiness(status=status, version=__version__, components=components))

    return router

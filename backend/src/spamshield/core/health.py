"""How features report their health without depending on each other."""

from __future__ import annotations

from collections.abc import Callable
from enum import StrEnum

from pydantic import BaseModel


class ComponentStatus(StrEnum):
    OK = "ok"
    UNAVAILABLE = "unavailable"


class ServiceStatus(StrEnum):
    OK = "ok"
    DEGRADED = "degraded"
    UNAVAILABLE = "unavailable"


class Component(BaseModel):
    """One dependency. The service can work without those that are not required."""

    name: str
    status: ComponentStatus
    required: bool


type ComponentCheck = Callable[[], Component]


def summarise(components: list[Component]) -> ServiceStatus:
    failing = [c for c in components if c.status is not ComponentStatus.OK]
    if any(c.required for c in failing):
        return ServiceStatus.UNAVAILABLE
    return ServiceStatus.DEGRADED if failing else ServiceStatus.OK

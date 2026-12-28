"""The response format shared by every endpoint."""

from __future__ import annotations

from pydantic import BaseModel

from spamshield.core.logging import request_id_var


class Meta(BaseModel):
    request_id: str


class Envelope[T](BaseModel):
    """A successful response."""

    data: T
    meta: Meta


class ErrorDetail(BaseModel):
    field: str
    message: str


class ErrorBody(BaseModel):
    code: str
    message: str
    details: list[ErrorDetail] = []


class ErrorEnvelope(BaseModel):
    """An unsuccessful response."""

    error: ErrorBody
    meta: Meta


def current_meta() -> Meta:
    return Meta(request_id=request_id_var.get() or "")


def ok[T](data: T) -> Envelope[T]:
    return Envelope(data=data, meta=current_meta())

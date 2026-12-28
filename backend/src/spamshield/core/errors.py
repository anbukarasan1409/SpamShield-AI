"""Errors that are safe to show to clients, and their conversion to responses."""

from __future__ import annotations

from collections.abc import Mapping

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from spamshield.core.responses import ErrorBody, ErrorDetail, ErrorEnvelope, current_meta

_CODES = {404: "not_found", 405: "method_not_allowed"}


class ApiError(HTTPException):
    """An expected failure with a stable code that clients can rely on."""

    def __init__(
        self, status_code: int, code: str, message: str, headers: Mapping[str, str] | None = None
    ) -> None:
        super().__init__(status_code, detail=message, headers=headers)
        self.code = code


def error_response(
    status_code: int,
    code: str,
    message: str,
    details: list[ErrorDetail] | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    body = ErrorEnvelope(
        error=ErrorBody(code=code, message=message, details=details or []), meta=current_meta()
    )
    return JSONResponse(body.model_dump(), status_code=status_code, headers=headers)


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(HTTPException)
    async def handle_http_error(_: Request, exc: HTTPException) -> JSONResponse:
        code = exc.code if isinstance(exc, ApiError) else _CODES.get(exc.status_code, "request_failed")
        return error_response(exc.status_code, code, str(exc.detail), headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        # The submitted value is left out on purpose: it may be private message text.
        details = [
            ErrorDetail(field=".".join(str(part) for part in error["loc"][1:]), message=error["msg"])
            for error in exc.errors()
        ]
        return error_response(422, "validation_error", "The request is not valid.", details)

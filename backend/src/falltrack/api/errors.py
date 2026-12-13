"""Formato de erro padronizado e mapeamento das exceções para status HTTP.

Formato: ``{"error": {"code", "message", "request_id", "details"}}``. Detalhes
internos (stack trace, caminhos, saída de ferramentas) ficam só nos logs.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from ..domain.errors import (
    CapacityError,
    ConflictError,
    DependencyMissingError,
    DomainError,
    FitError,
    InsufficientDataError,
    InvalidInputError,
    JobCancelledError,
    JobTimeoutError,
    NotFoundError,
    PayloadTooLargeError,
    RateLimitedError,
    UnsupportedMediaError,
)
from ..logging_setup import request_id_var

logger = logging.getLogger(__name__)

MAX_DETAILS = 20
_STATUS_BY_ERROR: tuple[tuple[type[DomainError], int], ...] = (
    (NotFoundError, 404),
    (ConflictError, 409),
    (JobCancelledError, 409),
    (PayloadTooLargeError, 413),
    (UnsupportedMediaError, 415),
    (InvalidInputError, 422),
    (InsufficientDataError, 422),
    (FitError, 422),
    (RateLimitedError, 429),
    (CapacityError, 429),
    (DependencyMissingError, 503),
    (JobTimeoutError, 504),
)
_HTTP_MESSAGES = {
    404: "Recurso não encontrado.",
    405: "Método não permitido.",
}


def error_body(
    code: str, message: str, details: list[dict[str, str]] | None = None
) -> dict[str, Any]:
    """Corpo de erro padronizado."""
    return {
        "error": {
            "code": code,
            "message": message,
            "request_id": request_id_var.get(),
            "details": details,
        }
    }


def _status_for(exc: DomainError) -> int:
    for error_type, status in _STATUS_BY_ERROR:
        if isinstance(exc, error_type):
            return status
    return 400


async def _domain_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, DomainError)  # noqa: S101 - registrado só para DomainError
    status = _status_for(exc)
    logger.info("domain_error", extra={"code": exc.code, "status": status})
    return JSONResponse(status_code=status, content=error_body(exc.code, exc.message))


async def _validation_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)  # noqa: S101
    details = []
    for item in exc.errors()[:MAX_DETAILS]:
        location = ".".join(str(part) for part in item.get("loc", ()) if part != "body")
        details.append({"field": location, "message": str(item.get("msg", ""))})
    return JSONResponse(
        status_code=422,
        content=error_body("invalid_input", "Alguns parâmetros enviados são inválidos.", details),
    )


async def _http_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, StarletteHTTPException)  # noqa: S101
    message = _HTTP_MESSAGES.get(exc.status_code, "Requisição inválida.")
    return JSONResponse(
        status_code=exc.status_code,
        content=error_body("http_error", message),
        headers=getattr(exc, "headers", None),
    )


async def _unexpected_error(_: Request, exc: Exception) -> JSONResponse:
    logger.error("unhandled_error", exc_info=exc)
    return JSONResponse(
        status_code=500,
        content=error_body("internal_error", "Ocorreu um erro interno. Tente novamente."),
    )


def install_error_handlers(app: FastAPI) -> None:
    """Registra os tratadores de erro."""
    app.add_exception_handler(DomainError, _domain_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
    app.add_exception_handler(StarletteHTTPException, _http_error)
    app.add_exception_handler(Exception, _unexpected_error)

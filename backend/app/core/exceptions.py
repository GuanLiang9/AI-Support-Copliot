"""Domain exceptions and FastAPI exception handlers.

Services raise semantic exceptions (``NotFoundError``, ``PermissionDeniedError`` …)
and never import HTTP status codes. The API layer translates them to HTTP
responses via the handlers registered in :func:`register_exception_handlers`.
This keeps the core business logic transport-agnostic (Clean Architecture).
"""
from __future__ import annotations

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.core.logging import get_logger

logger = get_logger(__name__)


class AppError(Exception):
    """Base class for all domain errors. Carries an HTTP status + message."""

    status_code: int = status.HTTP_400_BAD_REQUEST
    code: str = "app_error"

    def __init__(self, message: str | None = None) -> None:
        self.message = message or self.__class__.__doc__ or "Application error"
        super().__init__(self.message)


class NotFoundError(AppError):
    """Requested resource was not found."""

    status_code = status.HTTP_404_NOT_FOUND
    code = "not_found"


class ConflictError(AppError):
    """Resource already exists or violates a uniqueness constraint."""

    status_code = status.HTTP_409_CONFLICT
    code = "conflict"


class ValidationError(AppError):
    """Input failed a business validation rule."""

    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    code = "validation_error"


class AuthenticationError(AppError):
    """Credentials are missing or invalid."""

    status_code = status.HTTP_401_UNAUTHORIZED
    code = "authentication_error"


class PermissionDeniedError(AppError):
    """Authenticated user lacks the required role/permission."""

    status_code = status.HTTP_403_FORBIDDEN
    code = "permission_denied"


class ProviderError(AppError):
    """An upstream provider (LLM / embeddings) failed."""

    status_code = status.HTTP_502_BAD_GATEWAY
    code = "provider_error"


def register_exception_handlers(app: FastAPI) -> None:
    """Register handlers that map domain errors to JSON HTTP responses."""

    @app.exception_handler(AppError)
    async def _handle_app_error(_: Request, exc: AppError) -> JSONResponse:
        if exc.status_code >= 500:
            logger.error("Domain error: %s", exc.message, extra={"code": exc.code})
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": {"code": exc.code, "message": exc.message}},
        )

    @app.exception_handler(Exception)
    async def _handle_unexpected(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled exception: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": {
                    "code": "internal_error",
                    "message": "An unexpected error occurred.",
                }
            },
        )

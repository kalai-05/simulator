from __future__ import annotations


class AppException(Exception):
    """Base class for all domain/application exceptions.

    Caught centrally by app.core.exception_handlers and translated into a
    consistent JSON error response — routers and services should raise these
    instead of HTTPException so error formatting stays uniform.
    """

    status_code: int = 500
    error_code: str = "internal_error"

    def __init__(
        self,
        message: str,
        *,
        error_code: str | None = None,
        details: dict | None = None,
    ) -> None:
        self.message = message
        self.error_code = error_code or self.error_code
        self.details = details or {}
        super().__init__(message)


class BadRequestException(AppException):
    status_code = 400
    error_code = "bad_request"


class UnauthorizedException(AppException):
    status_code = 401
    error_code = "unauthorized"


class ForbiddenException(AppException):
    status_code = 403
    error_code = "forbidden"


class NotFoundException(AppException):
    status_code = 404
    error_code = "not_found"


class ConflictException(AppException):
    status_code = 409
    error_code = "conflict"


class UnprocessableEntityException(AppException):
    status_code = 422
    error_code = "unprocessable_entity"

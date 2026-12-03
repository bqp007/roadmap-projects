import logging
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

# starlette package is a lightweight ASGI framework/toolkit, which is ideal for building high performance asyncio services. FastAPI is actually built on top of Starlette.

logger = logging.getLogger(__name__)


class AppError(Exception):
    """
    Base class for application-specific errors.
    """

    status_code = 400
    code = "BAD_REQUEST"

    def __init__(self, message: str, details: object = None) -> None:

        super().__init__(message)
        self.message = message
        self.details = details


class NotFoundError(AppError):
    """
    Raised when a requested resource is not found.
    """

    status_code = HTTPStatus.NOT_FOUND  # defined by the HTTP standard, 404
    code = "NOT_FOUND"


class UnauthorizedError(AppError):
    """
    Raised when the caller is not logged in, or their token is invalid/expired.
    """

    status_code = HTTPStatus.UNAUTHORIZED  # defined by the HTTP standard, 401
    code = "UNAUTHORIZED"


class ForbiddenError(AppError):
    """
    Raised when the caller is logged in, but does not have permission to access the resource.
    """

    status_code = HTTPStatus.FORBIDDEN  # defined by the HTTP standard, 403
    code = "FORBIDDEN"


class ConflictError(AppError):
    """
    Raised when a request could not be completed due to a conflict with the current state of the resource.
    """

    status_code = HTTPStatus.CONFLICT  # defined by the HTTP standard, 409
    code = "CONFLICT"


class OutOfStockError(AppError):
    """
    Raised when a requested quantity is more than the stock available.
    """

    status_code = HTTPStatus.CONFLICT  # 409
    code = "OUT_OF_STOCK"


class EmptyCartError(AppError):
    """
    Raised when the user checks out with nothing in the cart.
    """

    status_code = HTTPStatus.BAD_REQUEST  # 400
    code = "EMPTY_CART"


class InvalidStatusTransitionError(AppError):
    """
    Raised when an order cannot move to the requested status, such as shipped -> pending.
    """

    status_code = HTTPStatus.CONFLICT  # 409: the order's current status does not allow it
    code = "INVALID_STATUS_TRANSITION"


class InvalidWebhookError(AppError):
    """
    Raised when a webhook request is not signed by Stripe (missing, wrong, or old signature).
    """

    status_code = HTTPStatus.BAD_REQUEST  # 400
    code = "INVALID_SIGNATURE"


class PaymentProviderError(AppError):
    """
    Raised when Stripe cannot be reached or refuses a request.
    """

    status_code = HTTPStatus.BAD_GATEWAY  # 502: a server we depend on failed, not the client
    code = "PAYMENT_PROVIDER_ERROR"


class UnprocessableError(AppError):
    """
    Raised when a request is well-formed but refers to something invalid (e.g. an unknown category).
    """

    status_code = HTTPStatus.UNPROCESSABLE_CONTENT  # 422
    code = "VALIDATION_ERROR"


def exception_response(
    status_code: int, code: str, message: str, details: object = None
) -> JSONResponse:
    """
    Helper function to create a JSON response for errors.
    """
    error = {"code": code, "message": message}

    if details is not None:
        error["details"] = jsonable_encoder(details)

    return JSONResponse(status_code=status_code, content={"error": error})


async def handle_app_exceptions(request: Request, exception: AppError) -> JSONResponse:
    """
    FastAPI exception handler for AppError.
    """

    return exception_response(
        exception.status_code, exception.code, exception.message, exception.details
    )


async def handle_validation_exceptions(
    request: Request, exception: RequestValidationError
) -> JSONResponse:
    """
    FastAPI exception handler for request validation errors.
    """

    return exception_response(
        422, "VALIDATION_ERROR", "Request validation failed", exception.errors()
    )


async def handle_http_exceptions(
    request: Request, exception: StarletteHTTPException
) -> JSONResponse:
    """
    FastAPI exception handler for HTTP errors.
    """

    return exception_response(
        exception.status_code, HTTPStatus(exception.status_code).name, str(exception.detail)
    )


async def handle_unexpected_exceptions(request: Request, exception: Exception) -> JSONResponse:
    """
    FastAPI exception handler for unexpected errors.
    """

    logger.exception(f"Unexpected error on {request.method} and {request.url.path}")

    return exception_response(500, "INTERNAL_SERVER_ERROR", "An unexpected error occurred")


def register_exception_handlers(app: FastAPI):
    app.add_exception_handler(AppError, handle_app_exceptions)
    app.add_exception_handler(RequestValidationError, handle_validation_exceptions)
    app.add_exception_handler(StarletteHTTPException, handle_http_exceptions)
    app.add_exception_handler(Exception, handle_unexpected_exceptions)

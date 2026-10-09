from dataclasses import dataclass
from typing import Any, cast

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


@dataclass(slots=True)
class ApiError(Exception):
    code: str
    message: str
    status_code: int = 400


def _request_id(request: Request) -> str:
    return str(getattr(request.state, "request_id", "unavailable"))


def _envelope(request: Request, code: str, message: str) -> dict[str, str]:
    return {"code": code, "message": message, "request_id": _request_id(request)}


async def api_error_handler(request: Request, exc: Exception) -> JSONResponse:
    error = cast(ApiError, exc)
    return JSONResponse(
        status_code=error.status_code,
        content=_envelope(request, error.code, error.message),
    )


async def http_error_handler(request: Request, exc: Exception) -> JSONResponse:
    error = cast(StarletteHTTPException, exc)
    code = "NOT_FOUND" if error.status_code == 404 else "HTTP_ERROR"
    message = "Resource not found" if error.status_code == 404 else "Request could not be completed"
    return JSONResponse(status_code=error.status_code, content=_envelope(request, code, message))


async def validation_error_handler(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content=_envelope(request, "VALIDATION_ERROR", "Request validation failed"),
    )


async def unexpected_error_handler(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=500,
        content=_envelope(request, "INTERNAL_ERROR", "An unexpected error occurred"),
    )


ExceptionHandler = Any

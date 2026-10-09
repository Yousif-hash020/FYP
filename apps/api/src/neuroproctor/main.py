import logging

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from neuroproctor.common.config import Settings, get_settings
from neuroproctor.common.errors import (
    ApiError,
    api_error_handler,
    http_error_handler,
    unexpected_error_handler,
    validation_error_handler,
)
from neuroproctor.common.middleware import RequestContextMiddleware
from neuroproctor.modules.meta.router import router as meta_router


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved = settings or get_settings()
    logging.basicConfig(level=resolved.log_level, format="%(message)s")
    app = FastAPI(
        title="NeuroProctor Enterprise API",
        version=resolved.release,
        docs_url="/docs" if resolved.expose_docs else None,
        redoc_url=None,
        openapi_url="/openapi.json" if resolved.expose_docs else "/api/v1/openapi.json",
    )
    app.state.settings = resolved
    app.add_middleware(RequestContextMiddleware)
    app.add_exception_handler(ApiError, api_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(Exception, unexpected_error_handler)
    app.include_router(meta_router)
    return app


app = create_app()

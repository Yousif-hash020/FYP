import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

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
from neuroproctor.modules.identity.oidc import OIDCProviderClient
from neuroproctor.modules.identity.router import router as identity_router
from neuroproctor.modules.identity.service import IdentityService
from neuroproctor.modules.identity.store import InMemoryIdentityStore, RedisIdentityStore
from neuroproctor.modules.meta.router import router as meta_router


def create_app(
    settings: Settings | None = None, identity_service: IdentityService | None = None
) -> FastAPI:
    resolved = settings or get_settings()
    logging.basicConfig(level=resolved.log_level, format="%(message)s")
    closers: list[Callable[[], Awaitable[None]]] = []

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        del application
        try:
            yield
        finally:
            for close in reversed(closers):
                await close()

    app = FastAPI(
        lifespan=lifespan,
        title="NeuroProctor Enterprise API",
        version=resolved.release,
        docs_url="/docs" if resolved.expose_docs else None,
        redoc_url=None,
        openapi_url="/openapi.json" if resolved.expose_docs else "/api/v1/openapi.json",
    )
    app.state.settings = resolved
    app.dependency_overrides[get_settings] = lambda: resolved
    if identity_service is None and resolved.oidc_issuer:
        store = (
            InMemoryIdentityStore()
            if resolved.environment == "test"
            else RedisIdentityStore.from_url(resolved.redis_url)
        )
        provider = OIDCProviderClient(resolved)
        closers.append(provider.close)
        if isinstance(store, RedisIdentityStore):
            closers.append(store.close)
        identity_service = IdentityService(
            store,
            provider,
            transaction_ttl=resolved.oidc_transaction_ttl_seconds,
            session_ttl=resolved.session_ttl_seconds,
        )
    app.state.identity_service = identity_service
    app.add_middleware(RequestContextMiddleware)
    app.add_exception_handler(ApiError, api_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(Exception, unexpected_error_handler)
    app.include_router(meta_router)
    app.include_router(identity_router)
    return app


app = create_app()

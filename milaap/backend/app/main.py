"""Application factory."""

import logging
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.v1 import api_router
from app.core.config import get_settings
from app.core.errors import error_response, register_error_handlers, unhandled_error_response
from app.core.logging import configure_logging, request_id_var
from app.db.session import dispose_engine

logger = logging.getLogger("app")

REQUEST_ID_HEADER = "X-Request-ID"
_MAX_REQUEST_ID_LENGTH = 128
_DEFAULT_MAX_BODY_BYTES = 64 * 1024
_WEBHOOK_MAX_BODY_BYTES = 16 * 1024


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    logger.info(
        "Milaap API starting",
        extra={"version": __version__, "environment": settings.app_env},
    )
    yield
    await dispose_engine()
    logger.info("Milaap API stopped")


def _incoming_request_id(request: Request) -> str:
    supplied = request.headers.get(REQUEST_ID_HEADER, "").strip()
    if supplied and len(supplied) <= _MAX_REQUEST_ID_LENGTH and supplied.isprintable():
        return supplied
    return uuid.uuid4().hex


async def request_context_middleware(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    request_id = _incoming_request_id(request)
    token = request_id_var.set(request_id)
    started = time.perf_counter()
    status_code = 500
    try:
        response: Response
        max_bytes = (
            _WEBHOOK_MAX_BODY_BYTES
            if request.url.path.endswith("/webhooks/sms")
            else _DEFAULT_MAX_BODY_BYTES
        )
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                if int(content_length) > max_bytes:
                    response = error_response(
                        413, "payload_too_large", "Request body exceeds the allowed size."
                    )
                    status_code = response.status_code
                    response.headers[REQUEST_ID_HEADER] = request_id
                    return response
            except ValueError:
                pass
        if request.method in {"POST", "PUT", "PATCH"}:
            body_bytes = await request.body()
            if len(body_bytes) > max_bytes:
                response = error_response(
                    413, "payload_too_large", "Request body exceeds the allowed size."
                )
                status_code = response.status_code
                response.headers[REQUEST_ID_HEADER] = request_id
                return response
        try:
            response = await call_next(request)
        except Exception as exc:
            # Rendered here rather than by Starlette's outermost ServerErrorMiddleware so the
            # 500 envelope still passes through CORS and carries the request ID.
            response = unhandled_error_response(request, exc)
        status_code = response.status_code
        response.headers[REQUEST_ID_HEADER] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        if "authorization" in request.headers:
            response.headers["Cache-Control"] = "no-store"
        return response
    finally:
        logger.info(
            "request",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status": status_code,
                "duration_ms": round((time.perf_counter() - started) * 1000, 1),
            },
        )
        request_id_var.reset(token)


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title="Milaap API",
        version=__version__,
        lifespan=lifespan,
        openapi_url=f"{settings.api_prefix}/openapi.json",
        docs_url=f"{settings.api_prefix}/docs",
        redoc_url=None,
    )

    @app.get("/")
    def root() -> dict[str, str]:
        return {
            "message": "Welcome to Milaap API",
            "status": "running",
            "version": __version__,
            "docs": f"{settings.api_prefix}/docs",
        }

    app.middleware("http")(request_context_middleware)
    # Added last so it is outermost: preflight and error responses still get CORS headers.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
                "http://localhost:3000",
                "http://localhost:5173",
                "https://milaap-frontend.onrender.com",
        ],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )

    register_error_handlers(app)
    app.include_router(api_router, prefix=settings.api_prefix)
    return app


app = create_app()

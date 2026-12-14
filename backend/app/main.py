"""FastAPI application entry point for VeriLens."""

from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import (
    admin,
    analytics,
    analyze,
    auth,
    dashboard,
    documents,
    evaluations,
    health,
    notifications,
    profile,
    settings as settings_routes,
    usage,
    user_settings,
)
from app.core.config import get_settings
from app.core.errors import (
    AppError,
    app_error_handler,
    http_exception_handler,
    unhandled_error_handler,
    validation_error_handler,
)
from app.core.logging import logger, request_id_ctx
from app.db.database import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    settings.ensure_directories()
    await init_db(settings.SQLITE_PATH)
    from app.services.auth_service import AuthService

    await AuthService().ensure_bootstrap_admin()
    logger.info("VeriLens backend initialized (env=%s, provider=%s)", settings.APP_ENV, settings.LLM_PROVIDER)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="VeriLens API",
        description="Real-Time LLM Hallucination X-Ray, Multi-Perspective Critique & Source Verification Engine",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_context_middleware(request: Request, call_next):
        req_id = request.headers.get("X-Request-ID") or str(uuid4())
        request.state.request_id = req_id
        token = request_id_ctx.set(req_id)
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = req_id
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["X-Frame-Options"] = "DENY"
            response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
            return response
        finally:
            request_id_ctx.reset(token)

    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(Exception, unhandled_error_handler)

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(profile.router)
    app.include_router(user_settings.router)
    app.include_router(dashboard.router)
    app.include_router(notifications.router)
    app.include_router(usage.router)
    app.include_router(admin.router)
    app.include_router(documents.router)
    app.include_router(analyze.router)
    app.include_router(evaluations.router)
    app.include_router(settings_routes.router)
    app.include_router(analytics.router)
    return app


app = create_app()

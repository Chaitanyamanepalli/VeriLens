"""Liveness and readiness endpoints."""

import httpx
from fastapi import APIRouter

from app.cache.memory_cache import get_cache
from app.core.config import get_settings
from app.db.database import get_db_connection
from app.schemas.common import HealthResponse, ReadinessResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(status="ok", app=settings.APP_NAME, environment=settings.APP_ENV)


@router.get("/api/v1/health/ready", response_model=ReadinessResponse)
async def readiness_check() -> ReadinessResponse:
    settings = get_settings()
    db_status = "ok"
    try:
        conn = await get_db_connection()
        await conn.execute("SELECT 1;")
        await conn.close()
    except Exception as exc:
        db_status = f"error: {type(exc).__name__}"

    ollama_reachable = False
    ollama_models: list[str] = []
    try:
        async with httpx.AsyncClient(timeout=2.5) as client:
            resp = await client.get(f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/tags")
            if resp.status_code == 200:
                ollama_reachable = True
                data = resp.json()
                ollama_models = [m.get("name", "") for m in data.get("models", []) if m.get("name")]
    except Exception:
        ollama_reachable = False

    cache_stats = get_cache(settings.CACHE_TTL_SECONDS).stats()
    return ReadinessResponse(
        status="ready" if db_status == "ok" else "degraded",
        database=db_status,
        cache="ok",
        default_provider=settings.LLM_PROVIDER,
        ollama_reachable=ollama_reachable,
        ollama_models=ollama_models,
        groq_configured=bool(settings.GROQ_API_KEY.strip()),
        tavily_configured=bool(settings.TAVILY_API_KEY.strip()),
        details={"cache_stats": cache_stats, "prompt_version": settings.PROMPT_VERSION},
    )

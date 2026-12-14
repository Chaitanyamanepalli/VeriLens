"""Provider catalog, configuration status, and demo presets endpoints."""

import json
from pathlib import Path

from fastapi import APIRouter, Depends

from app.api.deps_auth import AuthenticatedUser, get_current_user
from app.core.config import get_settings
from app.db.saas_repository import SaaSRepository
from app.schemas.evaluation import ProviderCatalogItem, ProvidersStatusResponse
from app.services.llm.ollama_provider import OllamaProvider

router = APIRouter(prefix="/api/v1/settings", tags=["settings"])


@router.get("/providers", response_model=ProvidersStatusResponse)
async def get_providers_status(
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ProvidersStatusResponse:
    settings = get_settings()
    user_prefs = await SaaSRepository().get_user_settings(current_user.id)
    effective_provider = user_prefs.default_provider or settings.LLM_PROVIDER
    ollama = OllamaProvider()
    ollama_up = await ollama.check_available()
    ollama_models = await ollama.list_models() if ollama_up else [settings.OLLAMA_MODEL, settings.OLLAMA_VERIFIER_MODEL]

    groq_configured = bool(settings.GROQ_API_KEY.strip())
    extra_groq = [m.strip() for m in settings.GROQ_EXTRA_MODELS.split(",") if m.strip()]
    groq_models = [settings.GROQ_MODEL, settings.GROQ_VERIFIER_MODEL, *extra_groq]
    # Deduplicate while preserving order
    groq_models = list(dict.fromkeys(m for m in groq_models if m))

    providers = [
        ProviderCatalogItem(
            id="ollama",
            name="Ollama (Local Zero-Cost)",
            available=ollama_up,
            configured=True,
            is_default=(settings.LLM_PROVIDER == "ollama"),
            models=ollama_models or [settings.OLLAMA_MODEL],
            notes="Local zero-API-cost inference via http://localhost:11434.",
        ),
        ProviderCatalogItem(
            id="groq",
            name="Groq Cloud (Free Tier)",
            available=groq_configured,
            configured=groq_configured,
            is_default=(settings.LLM_PROVIDER == "groq"),
            models=groq_models,
            notes="Optional free-tier cloud inference; falls back to Ollama if quota-limited.",
        ),
        ProviderCatalogItem(
            id="mock",
            name="Deterministic Test Provider",
            available=True,
            configured=True,
            is_default=(settings.LLM_PROVIDER == "mock"),
            models=["mock-test-v1"],
            notes="Offline deterministic provider for zero-cost automated testing.",
        ),
    ]

    presets = []
    fixtures_path = Path(__file__).resolve().parents[3] / "datasets" / "demo_fixtures.json"
    if fixtures_path.exists():
        try:
            presets = json.loads(fixtures_path.read_text(encoding="utf-8")).get("presets", [])
        except Exception:
            presets = []

    return ProvidersStatusResponse(
        default_provider=effective_provider,
        default_generator_model=user_prefs.default_generator_model
        or (settings.OLLAMA_MODEL if effective_provider == "ollama" else settings.GROQ_MODEL),
        default_verifier_model=user_prefs.default_verifier_model
        or (settings.OLLAMA_VERIFIER_MODEL if effective_provider == "ollama" else settings.GROQ_VERIFIER_MODEL),
        allow_local_fallback=settings.ALLOW_LOCAL_FALLBACK,
        tavily_configured=bool(settings.TAVILY_API_KEY.strip()),
        providers=providers,
        demo_presets=presets,
    )

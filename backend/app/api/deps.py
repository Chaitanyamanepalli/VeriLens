"""Shared FastAPI singleton dependencies."""

from functools import lru_cache

from app.cache.memory_cache import TTLCache, get_cache
from app.core.config import get_settings
from app.core.security import SlidingWindowRateLimiter
from app.db.repositories import AnalysisRepository, DocumentRepository, EvaluationRepository
from app.orchestrator.analysis_orchestrator import AnalysisOrchestrator, ProgressBroker
from app.services.evaluation.benchmark_service import BenchmarkService
from app.services.llm.provider_manager import AIProviderManager
from app.services.pdf_processor import PDFProcessingService


@lru_cache
def get_progress_broker() -> ProgressBroker:
    return ProgressBroker()


@lru_cache
def get_rate_limiter() -> SlidingWindowRateLimiter:
    return SlidingWindowRateLimiter(limit_per_minute=get_settings().RATE_LIMIT_PER_MINUTE)


@lru_cache
def get_provider_manager() -> AIProviderManager:
    return AIProviderManager()


def get_orchestrator() -> AnalysisOrchestrator:
    settings = get_settings()
    return AnalysisOrchestrator(
        provider_manager=get_provider_manager(),
        document_repo=DocumentRepository(),
        analysis_repo=AnalysisRepository(),
        cache=get_cache(settings.CACHE_TTL_SECONDS),
        progress_broker=get_progress_broker(),
    )


def get_pdf_service() -> PDFProcessingService:
    return PDFProcessingService(repository=DocumentRepository())


def get_benchmark_service() -> BenchmarkService:
    return BenchmarkService(
        provider_manager=get_provider_manager(),
        eval_repo=EvaluationRepository(),
    )

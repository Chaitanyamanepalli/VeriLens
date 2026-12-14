"""Pydantic schemas for evaluation benchmarks, analytics, and settings."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.common import ClaimStatus


class BenchmarkCase(BaseModel):
    id: str
    claim: str
    expected_status: ClaimStatus
    claim_type: str = "factual"
    domain: str = "general"
    expected_sources: list[str] = Field(default_factory=list)
    evidence: list[dict[str, Any]] = Field(default_factory=list)


class BenchmarkRunRequest(BaseModel):
    dataset_name: str = "verilens_benchmark_v1"
    provider: Literal["ollama", "groq", "mock"] | None = None
    model: str | None = None
    use_multi_agent: bool = True
    limit: int | None = Field(default=None, ge=1, le=200)


class ClassMetrics(BaseModel):
    precision: float
    recall: float
    f1: float
    support: int


class BenchmarkCaseResult(BaseModel):
    case_id: str
    claim: str
    claim_type: str
    expected_status: ClaimStatus
    predicted_status: ClaimStatus
    confidence: int
    correct: bool
    cited_evidence_valid: bool = True
    evidence_available: bool = True
    expected_source_defined: bool = False
    retrieval_hit_at_k: bool = False
    duration_ms: int
    rationale: str


class BenchmarkMetrics(BaseModel):
    total_cases: int
    accuracy: float
    macro_precision: float
    macro_recall: float
    macro_f1: float
    hallucinated_precision: float
    hallucinated_recall: float
    hallucinated_f1: float
    unsupported_to_hallucinated_errors: int
    brier_score: float
    retrieval_recall_at_k: float = 0.0
    citation_support_rate: float = 0.0
    estimated_cost_usd_per_case: float = 0.0
    per_class: dict[str, ClassMetrics]
    confusion_matrix: dict[str, dict[str, int]]
    latency_p50_ms: float
    latency_p95_ms: float


class BenchmarkRunResponse(BaseModel):
    run_id: str
    dataset_version: str
    provider: str
    model_id: str
    prompt_version: str
    use_multi_agent: bool
    metrics: BenchmarkMetrics
    results: list[BenchmarkCaseResult] = Field(default_factory=list)
    total_duration_ms: int
    created_at: datetime


class ProviderCatalogItem(BaseModel):
    id: str
    name: str
    available: bool
    configured: bool
    is_default: bool
    models: list[str] = Field(default_factory=list)
    notes: str = ""


class ProvidersStatusResponse(BaseModel):
    default_provider: str
    default_generator_model: str
    default_verifier_model: str
    allow_local_fallback: bool
    tavily_configured: bool
    providers: list[ProviderCatalogItem]
    demo_presets: list[dict[str, Any]] = Field(default_factory=list)


class AnalyticsSummaryResponse(BaseModel):
    total_analyses: int
    avg_trust_score: float
    avg_duration_ms: float
    p50_duration_ms: float
    p95_duration_ms: float
    cold_cache_p50_ms: float = 0.0
    warm_cache_p50_ms: float = 0.0
    total_claims: int
    verdict_distribution: dict[str, int]
    mode_distribution: dict[str, int]
    evidence_origin_distribution: dict[str, int] = Field(default_factory=dict)
    provider_usage: dict[str, int]
    cache_stats: dict[str, Any]
    recent_trend: list[dict[str, Any]] = Field(default_factory=list)

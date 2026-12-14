"""Operational analytics endpoint summarizing runs, latency, verdicts, and cache metrics."""

import math

from fastapi import APIRouter, Depends

from app.api.deps_auth import AuthenticatedUser, get_current_user
from app.cache.memory_cache import get_cache
from app.core.config import get_settings
from app.db.repositories import AnalysisRepository
from app.schemas.evaluation import AnalyticsSummaryResponse

router = APIRouter(prefix="/api/v1/analytics", tags=["analytics"])


@router.get("/summary", response_model=AnalyticsSummaryResponse)
async def get_analytics_summary(
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> AnalyticsSummaryResponse:
    settings = get_settings()
    repo = AnalysisRepository()
    items = await repo.list_analyses(limit=200, owner_id=current_user.id)
    cache_stats = get_cache(settings.CACHE_TTL_SECONDS).stats()

    if not items:
        return AnalyticsSummaryResponse(
            total_analyses=0,
            avg_trust_score=0.0,
            avg_duration_ms=0.0,
            p50_duration_ms=0.0,
            p95_duration_ms=0.0,
            total_claims=0,
            verdict_distribution={"verified": 0, "uncertain": 0, "hallucinated": 0},
            mode_distribution={"web": 0, "pdf": 0},
            provider_usage={},
            cache_stats=cache_stats,
            recent_trend=[],
        )

    total = len(items)
    avg_trust = round(sum(i.overall_trust_score for i in items) / total, 1)
    durations = sorted(i.total_duration_ms for i in items)
    avg_dur = round(sum(durations) / total, 1)
    p50 = float(durations[max(0, math.ceil(0.5 * total) - 1)])
    p95 = float(durations[max(0, math.ceil(0.95 * total) - 1)])

    verified = sum(i.verified_count for i in items)
    uncertain = sum(i.uncertain_count for i in items)
    hallucinated = sum(i.hallucinated_count for i in items)

    mode_dist = {
        "web": sum(1 for i in items if i.mode.value == "web"),
        "pdf": sum(1 for i in items if i.mode.value == "pdf"),
    }
    provider_usage: dict[str, int] = {}
    for i in items:
        key = f"{i.provider}/{i.model}"
        provider_usage[key] = provider_usage.get(key, 0) + 1

    cold_durs = sorted(
        i.total_duration_ms for i in items if i.evidence_origin.value != "cached_web"
    )
    warm_durs = sorted(
        i.total_duration_ms for i in items if i.evidence_origin.value == "cached_web"
    )
    cold_p50 = float(cold_durs[max(0, math.ceil(0.5 * len(cold_durs)) - 1)]) if cold_durs else 0.0
    warm_p50 = float(warm_durs[max(0, math.ceil(0.5 * len(warm_durs)) - 1)]) if warm_durs else 0.0

    origin_dist: dict[str, int] = {}
    for i in items:
        orig = i.evidence_origin.value
        origin_dist[orig] = origin_dist.get(orig, 0) + 1

    recent_trend = [
        {
            "label": f"#{idx + 1}",
            "trust_score": item.overall_trust_score,
            "duration_ms": item.total_duration_ms,
            "claims": item.total_claims,
        }
        for idx, item in enumerate(reversed(items[:15]))
    ]

    return AnalyticsSummaryResponse(
        total_analyses=total,
        avg_trust_score=avg_trust,
        avg_duration_ms=avg_dur,
        p50_duration_ms=p50,
        p95_duration_ms=p95,
        cold_cache_p50_ms=cold_p50,
        warm_cache_p50_ms=warm_p50,
        total_claims=verified + uncertain + hallucinated,
        verdict_distribution={
            "verified": verified,
            "uncertain": uncertain,
            "hallucinated": hallucinated,
        },
        mode_distribution=mode_dist,
        evidence_origin_distribution=origin_dist,
        provider_usage=provider_usage,
        cache_stats=cache_stats,
        recent_trend=recent_trend,
    )

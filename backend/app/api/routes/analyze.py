"""Analysis execution, SSE progress stream, history, healing, and claim reverification routes."""

import asyncio
import json
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse, StreamingResponse

from app.api.deps import get_orchestrator, get_progress_broker, get_rate_limiter
from app.api.deps_auth import AuthenticatedUser, get_current_user
from app.core.errors import AppError
from app.core.logging import logger
from app.db.repositories import AnalysisRepository, DocumentRepository, compute_trust_score
from app.db.saas_repository import SaaSRepository
from app.schemas.analysis import (
    AnalysisResponse,
    AnalysisSummaryItem,
    AnalyzeRequest,
    HealClaimRequest,
    HealClaimResponse,
    ReverifyClaimRequest,
)
from app.schemas.claim import ClaimSchema
from app.schemas.common import GroundingMode
from app.schemas.saas import (
    BulkDeleteAnalysesRequest,
    FavoriteAnalysisRequest,
    RenameAnalysisRequest,
)
from app.services.saas_service import UsageService

router = APIRouter(prefix="/api/v1", tags=["analysis"])

_background_tasks: set[asyncio.Task] = set()
_job_owners: dict[str, str] = {}


async def _apply_user_defaults(payload: AnalyzeRequest, user_id: str) -> AnalyzeRequest:
    user_prefs = await SaaSRepository().get_user_settings(user_id)
    opts = payload.options.model_copy()
    changed = False
    if opts.generator_provider is None and user_prefs.default_provider:
        opts.generator_provider = user_prefs.default_provider
        changed = True
    if opts.generator_model is None and user_prefs.default_generator_model:
        opts.generator_model = user_prefs.default_generator_model
        changed = True
    if opts.verifier_provider is None and user_prefs.default_provider:
        opts.verifier_provider = user_prefs.default_provider
        changed = True
    if opts.verifier_model is None and user_prefs.default_verifier_model:
        opts.verifier_model = user_prefs.default_verifier_model
        changed = True
    return payload.model_copy(update={"options": opts}) if changed else payload


@router.post("/analyze", response_model=AnalysisResponse)
async def create_analysis(
    request: Request,
    payload: AnalyzeRequest,
    analysis_id: str | None = Query(default=None),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> AnalysisResponse:
    client_ip = request.client.host if request.client else "local"
    get_rate_limiter().check(f"analyze:{client_ip}")
    usage = UsageService()
    await usage.check_analysis_allowed(current_user.id)

    effective_payload = await _apply_user_defaults(payload, current_user.id)
    orchestrator = get_orchestrator()
    try:
        res = await orchestrator.run_analysis(
            effective_payload, analysis_id=analysis_id, owner_id=current_user.id
        )
    except AppError as exc:
        await usage.record_analysis_failed(
            current_user.id,
            effective_payload.options.generator_provider or "default",
            effective_payload.options.generator_model or "default",
            exc.message,
        )
        raise
    await usage.record_analysis_completed(
        current_user.id, res.provider, res.model, res.analysis_id, user_email=current_user.email
    )
    return res


@router.post("/analyze/start", status_code=202)
async def start_analysis_job(
    request: Request,
    payload: AnalyzeRequest,
    analysis_id: str | None = Query(default=None),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> JSONResponse:
    """Start an analysis in the background to prevent browser/proxy HTTP timeouts on slow local models."""
    client_ip = request.client.host if request.client else "local"
    get_rate_limiter().check(f"analyze:{client_ip}")
    usage = UsageService()
    await usage.check_analysis_allowed(current_user.id)

    if payload.mode == GroundingMode.PDF:
        doc = await DocumentRepository().get_document(
            payload.document_id or "", owner_id=current_user.id
        )
        if doc is None:
            raise AppError(
                "DOCUMENT_NOT_FOUND",
                f"Document '{payload.document_id}' was not found.",
                status_code=404,
            )

    effective_payload = await _apply_user_defaults(payload, current_user.id)
    aid = analysis_id or str(uuid4())
    broker = get_progress_broker()
    orchestrator = get_orchestrator()
    _job_owners[aid] = current_user.id
    broker.set_status(aid, "running")

    async def _run_job() -> None:
        try:
            res = await orchestrator.run_analysis(
                effective_payload, analysis_id=aid, owner_id=current_user.id
            )
            broker.set_status(aid, "completed")
            await usage.record_analysis_completed(
                current_user.id,
                res.provider,
                res.model,
                aid,
                user_email=current_user.email,
            )
        except AppError as exc:
            logger.warning("Background analysis %s failed (%s): %s", aid, exc.code, exc.message)
            broker.set_status(aid, "failed", error=exc.message)
            await usage.record_analysis_failed(
                current_user.id,
                effective_payload.options.generator_provider or "default",
                effective_payload.options.generator_model or "default",
                exc.message,
            )
            await broker.publish(aid, None)
        except Exception as exc:
            logger.error("Background analysis %s crashed: %s", aid, exc)
            broker.set_status(aid, "failed", error="Analysis failed unexpectedly. Check backend logs.")
            await usage.record_analysis_failed(
                current_user.id,
                effective_payload.options.generator_provider or "default",
                effective_payload.options.generator_model or "default",
                "Analysis failed unexpectedly.",
            )
            await broker.publish(aid, None)

    task = asyncio.create_task(_run_job())
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)
    return JSONResponse(status_code=202, content={"analysis_id": aid, "status": "running"})


@router.get("/analyses/{analysis_id}/status")
async def get_analysis_job_status(
    analysis_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> dict[str, str | None]:
    job_owner = _job_owners.get(analysis_id)
    if job_owner is not None and job_owner != current_user.id:
        raise AppError(
            "FORBIDDEN",
            "You do not have permission to access this analysis status.",
            status_code=403,
        )
    broker = get_progress_broker()
    status = broker.get_status(analysis_id)
    if status is not None:
        return status
    existing = await AnalysisRepository().get_analysis(analysis_id, owner_id=current_user.id)
    if existing is not None:
        return {"analysis_id": analysis_id, "status": "completed", "error": None}
    raise AppError("ANALYSIS_NOT_FOUND", f"Analysis '{analysis_id}' not found.", status_code=404)


@router.get("/analyses", response_model=list[AnalysisSummaryItem])
async def list_analyses(
    limit: int = Query(default=50, ge=1, le=200),
    search: str = Query(default="", max_length=200),
    mode: str | None = Query(default=None, pattern="^(web|pdf)$"),
    verdict: str | None = Query(default=None, pattern="^(verified|uncertain|hallucinated)$"),
    date_from: str | None = Query(default=None, max_length=32),
    date_to: str | None = Query(default=None, max_length=32),
    favorites_only: bool = Query(default=False),
    sort: str = Query(default="newest", pattern="^(newest|oldest)$"),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> list[AnalysisSummaryItem]:
    repo = AnalysisRepository()
    return await repo.list_analyses(
        limit=limit,
        owner_id=current_user.id,
        search=search,
        mode=mode,
        verdict=verdict,
        date_from=date_from,
        date_to=date_to,
        favorites_only=favorites_only,
        sort=sort,
    )


@router.get("/analyses/{analysis_id}", response_model=AnalysisResponse)
async def get_analysis(
    analysis_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> AnalysisResponse:
    repo = AnalysisRepository()
    analysis = await repo.get_analysis(analysis_id, owner_id=current_user.id)
    if analysis is None:
        raise AppError("ANALYSIS_NOT_FOUND", f"Analysis '{analysis_id}' not found.", status_code=404)
    return analysis


@router.patch("/analyses/{analysis_id}/rename")
async def rename_analysis(
    analysis_id: str,
    body: RenameAnalysisRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> dict[str, str | bool]:
    repo = AnalysisRepository()
    ok = await repo.rename_analysis(analysis_id, body.title, owner_id=current_user.id)
    if not ok:
        raise AppError("ANALYSIS_NOT_FOUND", f"Analysis '{analysis_id}' not found.", status_code=404)
    return {"analysis_id": analysis_id, "title": body.title.strip(), "updated": True}


@router.patch("/analyses/{analysis_id}/favorite")
async def toggle_favorite_analysis(
    analysis_id: str,
    body: FavoriteAnalysisRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> dict[str, str | bool]:
    repo = AnalysisRepository()
    ok = await repo.toggle_favorite(analysis_id, body.is_favorite, owner_id=current_user.id)
    if not ok:
        raise AppError("ANALYSIS_NOT_FOUND", f"Analysis '{analysis_id}' not found.", status_code=404)
    return {"analysis_id": analysis_id, "is_favorite": body.is_favorite, "updated": True}


@router.post("/analyses/bulk-delete")
async def bulk_delete_analyses(
    body: BulkDeleteAnalysesRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> dict[str, int]:
    repo = AnalysisRepository()
    deleted_count = await repo.bulk_delete_analyses(body.analysis_ids, owner_id=current_user.id)
    return {"deleted_count": deleted_count}


@router.delete("/analyses/{analysis_id}")
async def delete_analysis(
    analysis_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> dict[str, bool | str]:
    repo = AnalysisRepository()
    deleted = await repo.delete_analysis(analysis_id, owner_id=current_user.id)
    if not deleted:
        raise AppError("ANALYSIS_NOT_FOUND", f"Analysis '{analysis_id}' not found.", status_code=404)
    return {"analysis_id": analysis_id, "deleted": True}


@router.get("/analyses/{analysis_id}/events")
async def stream_analysis_events(
    analysis_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    job_owner = _job_owners.get(analysis_id)
    if job_owner is not None and job_owner != current_user.id:
        raise AppError(
            "FORBIDDEN",
            "You do not have permission to stream events for this analysis.",
            status_code=403,
        )
    if job_owner is None:
        existing = await AnalysisRepository().get_analysis(analysis_id, owner_id=current_user.id)
        if existing is None and get_progress_broker().get_status(analysis_id) is None:
            raise AppError("ANALYSIS_NOT_FOUND", f"Analysis '{analysis_id}' not found.", status_code=404)
    broker = get_progress_broker()
    queue = broker.subscribe(analysis_id)

    async def event_generator():
        yield ": connected\n\n"
        try:
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=30.0)
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
                    continue
                if event is None:
                    yield "event: done\ndata: {}\n\n"
                    break
                yield f"data: {event.model_dump_json()}\n\n"
        finally:
            broker.unsubscribe(analysis_id, queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/analyses/{analysis_id}/claims/{claim_id}/heal", response_model=HealClaimResponse)
async def heal_claim(
    analysis_id: str,
    claim_id: str,
    body: HealClaimRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> HealClaimResponse:
    repo = AnalysisRepository()
    analysis = await repo.get_analysis(analysis_id, owner_id=current_user.id)
    if analysis is None:
        raise AppError("ANALYSIS_NOT_FOUND", f"Analysis '{analysis_id}' not found.", status_code=404)

    target = next((c for c in analysis.sentences if c.id == claim_id), None)
    if target is None:
        raise AppError("CLAIM_NOT_FOUND", f"Claim '{claim_id}' not found.", status_code=404)

    replacement = (body.corrected_text or target.corrected_text or "").strip()
    if not replacement:
        raise AppError(
            "NO_CORRECTION_AVAILABLE",
            "No grounded correction text is available to heal this claim.",
            status_code=400,
        )

    # PRD 13.4: mark healed, preserve original_text, mark healed_reverified=False until reverified
    updated_claim: ClaimSchema = target.model_copy(
        update={
            "current_text": replacement,
            "is_healed": True,
            "healed_reverified": False,
            "healed_at": datetime.now(timezone.utc),
        }
    )
    updated_summary = await repo.update_claim_after_heal_or_reverify(analysis_id, updated_claim)
    if updated_summary is None:
        raise AppError("ANALYSIS_NOT_FOUND", f"Analysis '{analysis_id}' not found.", status_code=404)
    score, v_cnt, u_cnt, h_cnt = updated_summary

    return HealClaimResponse(
        analysis_id=analysis_id,
        claim=updated_claim,
        overall_trust_score=score,
        verified_count=v_cnt,
        uncertain_count=u_cnt,
        hallucinated_count=h_cnt,
    )


@router.post("/analyses/{analysis_id}/claims/{claim_id}/reverify", response_model=HealClaimResponse)
async def reverify_claim(
    analysis_id: str,
    claim_id: str,
    body: ReverifyClaimRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> HealClaimResponse:
    repo = AnalysisRepository()
    existing = await repo.get_analysis(analysis_id, owner_id=current_user.id)
    if existing is None:
        raise AppError("ANALYSIS_NOT_FOUND", f"Analysis '{analysis_id}' not found.", status_code=404)
    orchestrator = get_orchestrator()
    updated_claim = await orchestrator.reverify_claim(analysis_id, claim_id, body)
    analysis = await repo.get_analysis(analysis_id, owner_id=current_user.id)
    assert analysis is not None
    score, v_cnt, u_cnt, h_cnt, _ = compute_trust_score(analysis.sentences)
    return HealClaimResponse(
        analysis_id=analysis_id,
        claim=updated_claim,
        overall_trust_score=score,
        verified_count=v_cnt,
        uncertain_count=u_cnt,
        hallucinated_count=h_cnt,
    )

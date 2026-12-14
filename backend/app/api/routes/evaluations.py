"""Hallucination benchmarking and evaluation endpoints."""

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_benchmark_service
from app.api.deps_auth import AuthenticatedUser, get_current_user
from app.core.errors import AppError
from app.db.repositories import EvaluationRepository
from app.schemas.evaluation import BenchmarkRunRequest, BenchmarkRunResponse

router = APIRouter(prefix="/api/v1/evaluations", tags=["evaluations"])


@router.post("/runs", response_model=BenchmarkRunResponse)
async def start_benchmark_run(
    req: BenchmarkRunRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> BenchmarkRunResponse:
    service = get_benchmark_service()
    return await service.run_benchmark(req, owner_id=current_user.id)


@router.get("/runs", response_model=list[BenchmarkRunResponse])
async def list_benchmark_runs(
    limit: int = Query(default=20, ge=1, le=100),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> list[BenchmarkRunResponse]:
    repo = EvaluationRepository()
    return await repo.list_runs(limit=limit, owner_id=current_user.id)


@router.get("/runs/{run_id}", response_model=BenchmarkRunResponse)
async def get_benchmark_run(
    run_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> BenchmarkRunResponse:
    repo = EvaluationRepository()
    run = await repo.get_run(run_id, owner_id=current_user.id)
    if run is None:
        raise AppError("EVALUATION_RUN_NOT_FOUND", f"Evaluation run '{run_id}' not found.", status_code=404)
    return run

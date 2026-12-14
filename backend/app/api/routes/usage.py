"""User resource usage & free-tier limit monitoring endpoints."""

from fastapi import APIRouter, Depends

from app.api.deps_auth import AuthenticatedUser, get_current_user
from app.db.saas_repository import SaaSRepository
from app.schemas.saas import UsageSummaryResponse

router = APIRouter(prefix="/api/v1/usage", tags=["usage"])


@router.get("", response_model=UsageSummaryResponse)
async def get_usage_summary(
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> UsageSummaryResponse:
    repo = SaaSRepository()
    return await repo.get_usage_summary(current_user.id)

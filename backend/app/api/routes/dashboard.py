"""Personalized user dashboard metrics and charts."""

from fastapi import APIRouter, Depends

from app.api.deps_auth import AuthenticatedUser, get_current_user
from app.db.saas_repository import SaaSRepository
from app.schemas.saas import UserDashboardResponse

router = APIRouter(prefix="/api/v1/dashboard", tags=["dashboard"])


@router.get("", response_model=UserDashboardResponse)
async def get_user_dashboard(
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> UserDashboardResponse:
    repo = SaaSRepository()
    return await repo.get_user_dashboard(current_user.id)

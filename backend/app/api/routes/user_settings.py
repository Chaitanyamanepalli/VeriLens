"""Per-user SaaS preferences & settings routes."""

from fastapi import APIRouter, Depends

from app.api.deps_auth import AuthenticatedUser, get_current_user
from app.db.saas_repository import SaaSRepository
from app.schemas.saas import UserSettingsSchema

router = APIRouter(prefix="/api/v1/user-settings", tags=["user-settings"])


@router.get("", response_model=UserSettingsSchema)
async def get_my_settings(
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> UserSettingsSchema:
    repo = SaaSRepository()
    return await repo.get_user_settings(current_user.id)


@router.put("", response_model=UserSettingsSchema)
async def update_my_settings(
    req: UserSettingsSchema,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> UserSettingsSchema:
    repo = SaaSRepository()
    return await repo.update_user_settings(current_user.id, req)

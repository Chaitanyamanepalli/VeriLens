"""In-app notification center endpoints."""

from fastapi import APIRouter, Depends, Query

from app.api.deps_auth import AuthenticatedUser, get_current_user
from app.core.errors import AppError
from app.db.saas_repository import SaaSRepository
from app.schemas.auth import GenericMessageResponse
from app.schemas.saas import NotificationListResponse

router = APIRouter(prefix="/api/v1/notifications", tags=["notifications"])


@router.get("", response_model=NotificationListResponse)
async def list_notifications(
    limit: int = Query(default=50, ge=1, le=200),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> NotificationListResponse:
    repo = SaaSRepository()
    unread_count, items = await repo.list_notifications(current_user.id, limit=limit)
    return NotificationListResponse(unread_count=unread_count, items=items)


@router.post("/{notification_id}/read", response_model=GenericMessageResponse)
async def mark_notification_read(
    notification_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> GenericMessageResponse:
    repo = SaaSRepository()
    ok = await repo.mark_notification_read(current_user.id, notification_id)
    if not ok:
        raise AppError("NOTIFICATION_NOT_FOUND", "Notification not found.", status_code=404)
    return GenericMessageResponse(message="Notification marked as read.")


@router.post("/read-all", response_model=GenericMessageResponse)
async def mark_all_notifications_read(
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> GenericMessageResponse:
    repo = SaaSRepository()
    await repo.mark_all_notifications_read(current_user.id)
    return GenericMessageResponse(message="All notifications marked as read.")


@router.delete("/{notification_id}", response_model=GenericMessageResponse)
async def delete_notification(
    notification_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> GenericMessageResponse:
    repo = SaaSRepository()
    ok = await repo.delete_notification(current_user.id, notification_id)
    if not ok:
        raise AppError("NOTIFICATION_NOT_FOUND", "Notification not found.", status_code=404)
    return GenericMessageResponse(message="Notification deleted.")

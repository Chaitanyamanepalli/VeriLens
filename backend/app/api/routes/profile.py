"""Authenticated user profile, avatar upload, password change, export, and account deletion routes."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Body, Depends, File, Request, Response, UploadFile
from fastapi.responses import FileResponse

from app.api.deps_auth import AuthenticatedUser, get_current_user
from app.api.routes.auth import REFRESH_COOKIE_NAME
from app.core.auth_security import (
    generate_opaque_token,
    hash_password,
    hash_token,
    validate_password_strength,
    verify_password,
)
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.mailer import send_auth_email
from app.db.auth_repository import AuthRepository
from app.db.saas_repository import SaaSRepository
from app.schemas.auth import GenericMessageResponse
from app.schemas.saas import (
    ChangePasswordRequest,
    DeleteAccountRequest,
    UpdateProfileRequest,
    UserProfileResponse,
)
from app.services.saas_service import NotificationService, unlink_files_safely

router = APIRouter(prefix="/api/v1/profile", tags=["profile"])

_ALLOWED_IMAGE_TYPES = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/webp": ".webp",
}
_MAX_AVATAR_BYTES = 2 * 1024 * 1024


@router.get("", response_model=UserProfileResponse)
async def get_my_profile(
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> UserProfileResponse:
    repo = SaaSRepository()
    profile = await repo.get_profile(current_user.id)
    if profile is None:
        raise AppError("PROFILE_NOT_FOUND", "User profile not found.", status_code=404)
    return profile


@router.patch("", response_model=UserProfileResponse)
async def update_my_profile(
    req: UpdateProfileRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> UserProfileResponse:
    saas_repo = SaaSRepository()
    auth_repo = AuthRepository()
    settings = get_settings()

    if req.email is not None and req.email.strip().lower() != current_user.email.lower():
        existing = await auth_repo.get_user_by_email(req.email)
        if existing and existing["id"] != current_user.id:
            raise AppError(
                "EMAIL_ALREADY_REGISTERED",
                "That email address is already registered to another account.",
                status_code=409,
            )
        await saas_repo.update_user_email(current_user.id, req.email)
        raw_token = generate_opaque_token()
        exp = datetime.now(timezone.utc) + timedelta(minutes=settings.EMAIL_VERIFICATION_TTL_MINUTES)
        await auth_repo.create_email_verification_token(
            user_id=current_user.id,
            token_hash=hash_token(raw_token),
            expires_at=exp,
        )
        verify_url = f"{settings.FRONTEND_APP_URL.rstrip('/')}/verify-email?token={raw_token}"
        await send_auth_email(
            recipient_email=req.email,
            subject="Verify your updated VeriLens email",
            body_text=f"Confirm your updated email address by visiting:\n{verify_url}\n\nToken: {raw_token}",
        )

    await saas_repo.update_profile(
        user_id=current_user.id,
        full_name=req.full_name,
        bio=req.bio,
        organization=req.organization,
        tz=req.timezone,
        date_format=req.date_format,
    )
    await auth_repo.write_audit_log(
        action="profile_updated",
        actor_user_id=current_user.id,
        resource_type="user",
        resource_id=current_user.id,
    )
    profile = await saas_repo.get_profile(current_user.id)
    assert profile is not None
    return profile


@router.post("/avatar", response_model=UserProfileResponse)
async def upload_avatar(
    file: UploadFile = File(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> UserProfileResponse:
    content_type = (file.content_type or "").lower()
    if content_type not in _ALLOWED_IMAGE_TYPES:
        raise AppError(
            "INVALID_AVATAR_TYPE",
            "Profile picture must be a PNG, JPEG, or WebP image.",
            status_code=400,
        )
    payload = await file.read()
    if not payload or len(payload) > _MAX_AVATAR_BYTES:
        raise AppError(
            "INVALID_AVATAR_SIZE",
            "Profile picture must be between 1 byte and 2 MB.",
            status_code=400,
        )

    settings = get_settings()
    avatar_dir = Path(settings.AVATAR_DIR).resolve()
    avatar_dir.mkdir(parents=True, exist_ok=True)
    ext = _ALLOWED_IMAGE_TYPES[content_type]
    dest_path = (avatar_dir / f"{current_user.id}{ext}").resolve()

    saas_repo = SaaSRepository()
    old_path = await saas_repo.get_avatar_path(current_user.id)
    if old_path and old_path != str(dest_path):
        unlink_files_safely([old_path])

    dest_path.write_bytes(payload)
    await saas_repo.set_avatar_path(current_user.id, str(dest_path))

    profile = await saas_repo.get_profile(current_user.id)
    assert profile is not None
    return profile


@router.get("/avatar/{user_id}")
async def get_avatar_image(user_id: str) -> FileResponse:
    saas_repo = SaaSRepository()
    avatar_path = await saas_repo.get_avatar_path(user_id)
    if not avatar_path:
        raise AppError("AVATAR_NOT_FOUND", "Avatar not found.", status_code=404)
    settings = get_settings()
    allowed_root = Path(settings.AVATAR_DIR).resolve()
    resolved = Path(avatar_path).resolve()
    if allowed_root not in resolved.parents or not resolved.exists():
        raise AppError("AVATAR_NOT_FOUND", "Avatar file not found.", status_code=404)
    return FileResponse(path=str(resolved))


@router.post("/change-password", response_model=GenericMessageResponse)
async def change_password(
    req: ChangePasswordRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> GenericMessageResponse:
    auth_repo = AuthRepository()
    user_row = await auth_repo.get_user_by_id(current_user.id)
    if user_row is None or not verify_password(req.current_password, user_row["password_hash"]):
        raise AppError(
            "INVALID_CURRENT_PASSWORD",
            "Current password is incorrect.",
            status_code=400,
        )

    validate_password_strength(req.new_password)
    saas_repo = SaaSRepository()
    await saas_repo.update_user_password(
        user_id=current_user.id,
        new_password_hash=hash_password(req.new_password),
        keep_session_id=current_user.session_id,
    )
    client_ip = request.client.host if request.client else ""
    await auth_repo.write_audit_log(
        action="password_changed",
        actor_user_id=current_user.id,
        resource_type="user",
        resource_id=current_user.id,
        ip_address=client_ip,
    )
    await NotificationService(saas_repo).notify(
        user_id=current_user.id,
        category="security",
        notif_type="password_changed",
        title="Password Changed",
        message="Your password was updated and all other active sessions were signed out.",
        user_email=current_user.email,
    )
    return GenericMessageResponse(
        message="Password updated successfully. Other active sessions have been signed out."
    )


@router.get("/export")
async def export_my_data(
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    saas_repo = SaaSRepository()
    return await saas_repo.export_user_data(current_user.id)


async def _perform_account_deletion(
    req: DeleteAccountRequest,
    request: Request,
    response: Response,
    current_user: AuthenticatedUser,
) -> GenericMessageResponse:
    if req.confirm_text.strip().upper() != "DELETE":
        raise AppError(
            "CONFIRMATION_REQUIRED",
            "Type DELETE to permanently delete your account.",
            status_code=400,
        )
    auth_repo = AuthRepository()
    user_row = await auth_repo.get_user_by_id(current_user.id)
    if user_row is None or not verify_password(req.password, user_row["password_hash"]):
        raise AppError("INVALID_PASSWORD", "Password verification failed.", status_code=401)

    settings = get_settings()
    client_ip = request.client.host if request.client else ""
    await auth_repo.write_audit_log(
        action="account_deleted",
        actor_user_id=current_user.id,
        resource_type="user",
        resource_id=current_user.id,
        ip_address=client_ip,
    )
    saas_repo = SaaSRepository()
    files_to_remove = await saas_repo.delete_user_and_owned_data(current_user.id)
    unlink_files_safely(files_to_remove)
    response.delete_cookie(key=REFRESH_COOKIE_NAME, path="/api/v1/auth")
    return GenericMessageResponse(message="Your account and all owned data have been permanently deleted.")


@router.post("/delete", response_model=GenericMessageResponse)
async def delete_account_post(
    req: DeleteAccountRequest,
    request: Request,
    response: Response,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> GenericMessageResponse:
    return await _perform_account_deletion(req, request, response, current_user)


@router.delete("", response_model=GenericMessageResponse)
async def delete_account(
    request: Request,
    response: Response,
    req: DeleteAccountRequest = Body(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> GenericMessageResponse:
    return await _perform_account_deletion(req, request, response, current_user)

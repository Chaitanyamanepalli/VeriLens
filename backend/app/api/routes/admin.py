"""Administrator overview, user management, and system monitoring routes."""

import httpx
from fastapi import APIRouter, Depends, Query, Request

from app.api.deps_auth import AuthenticatedUser, require_admin
from app.core.config import get_settings
from app.core.errors import AppError
from app.db.auth_repository import AuthRepository
from app.db.database import get_db_connection
from app.db.saas_repository import SaaSRepository
from app.schemas.auth import GenericMessageResponse
from app.schemas.saas import (
    AdminOverviewResponse,
    AdminSystemMonitoringResponse,
    AdminUpdateUserRequest,
    AdminUserItem,
)
from app.services.saas_service import unlink_files_safely

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


async def _probe_ollama() -> tuple[bool, list[str]]:
    settings = get_settings()
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            resp = await client.get(f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/tags")
            if resp.status_code == 200:
                models = [m.get("name", "") for m in resp.json().get("models", []) if m.get("name")]
                return True, models
    except Exception:
        pass
    return False, []


@router.get("/overview", response_model=AdminOverviewResponse)
async def get_admin_overview(
    _: AuthenticatedUser = Depends(require_admin),
) -> AdminOverviewResponse:
    settings = get_settings()
    repo = SaaSRepository()
    agg = await repo.get_admin_aggregates()
    ollama_ok, _ = await _probe_ollama()
    return AdminOverviewResponse(
        total_users=agg["total_users"],
        active_users=agg["active_users"],
        total_analyses=agg["total_analyses"],
        total_claims_checked=agg["total_claims_checked"],
        total_pdfs_uploaded=agg["total_pdfs_uploaded"],
        failed_analyses=agg["failed_analyses"],
        total_storage_bytes=agg["total_storage_bytes"],
        ollama_reachable=ollama_ok,
        groq_configured=bool(settings.GROQ_API_KEY.strip()),
        tavily_configured=bool(settings.TAVILY_API_KEY.strip()),
    )


@router.get("/users", response_model=list[AdminUserItem])
async def list_users(
    search: str = Query(default="", max_length=120),
    status: str = Query(default="all", pattern="^(all|active|inactive|unverified)$"),
    _: AuthenticatedUser = Depends(require_admin),
) -> list[AdminUserItem]:
    repo = SaaSRepository()
    return await repo.list_admin_users(search=search, status_filter=status)


@router.patch("/users/{target_user_id}", response_model=GenericMessageResponse)
async def update_user_account(
    target_user_id: str,
    req: AdminUpdateUserRequest,
    request: Request,
    admin_user: AuthenticatedUser = Depends(require_admin),
) -> GenericMessageResponse:
    if target_user_id == admin_user.id and (req.is_active is False or req.role == "user"):
        raise AppError(
            "SELF_LOCKOUT_PREVENTED",
            "Administrators cannot deactivate or demote their own active admin account.",
            status_code=400,
        )
    repo = SaaSRepository()
    updated = await repo.admin_update_user(
        target_user_id=target_user_id,
        role=req.role,
        is_active=req.is_active,
        is_verified=req.is_verified,
    )
    if not updated:
        raise AppError("USER_NOT_FOUND", "Target user not found.", status_code=404)

    client_ip = request.client.host if request.client else ""
    await AuthRepository().write_audit_log(
        action="admin_updated_user",
        actor_user_id=admin_user.id,
        resource_type="user",
        resource_id=target_user_id,
        ip_address=client_ip,
        details=req.model_dump(exclude_none=True),
    )
    return GenericMessageResponse(message="User account updated.")


@router.delete("/users/{target_user_id}", response_model=GenericMessageResponse)
async def delete_user_account(
    target_user_id: str,
    request: Request,
    admin_user: AuthenticatedUser = Depends(require_admin),
) -> GenericMessageResponse:
    if target_user_id == admin_user.id:
        raise AppError(
            "SELF_DELETE_PREVENTED",
            "Use My Profile to delete your own account.",
            status_code=400,
        )
    auth_repo = AuthRepository()
    target = await auth_repo.get_user_by_id(target_user_id)
    if target is None:
        raise AppError("USER_NOT_FOUND", "Target user not found.", status_code=404)

    files_to_remove = await SaaSRepository().delete_user_and_owned_data(target_user_id)
    unlink_files_safely(files_to_remove)
    client_ip = request.client.host if request.client else ""
    await auth_repo.write_audit_log(
        action="admin_deleted_user",
        actor_user_id=admin_user.id,
        resource_type="user",
        resource_id=target_user_id,
        ip_address=client_ip,
    )
    return GenericMessageResponse(message="User and owned data removed.")


@router.get("/monitoring", response_model=AdminSystemMonitoringResponse)
async def get_system_monitoring(
    _: AuthenticatedUser = Depends(require_admin),
) -> AdminSystemMonitoringResponse:
    settings = get_settings()
    db_status = "ok"
    try:
        conn = await get_db_connection()
        await conn.execute("SELECT 1;")
        await conn.close()
    except Exception as exc:
        db_status = f"error: {type(exc).__name__}"

    ollama_ok, ollama_models = await _probe_ollama()
    agg = await SaaSRepository().get_admin_aggregates()
    return AdminSystemMonitoringResponse(
        backend_status="ok",
        database_status=db_status,
        ollama_reachable=ollama_ok,
        ollama_models=ollama_models,
        groq_configured=bool(settings.GROQ_API_KEY.strip()),
        tavily_configured=bool(settings.TAVILY_API_KEY.strip()),
        failed_analyses=agg["failed_analyses"],
        partial_claim_errors=agg["partial_claim_errors"],
        provider_usage=agg["provider_usage"],
        recent_audit_logs=agg["recent_audit_logs"],
    )

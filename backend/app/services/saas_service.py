"""SaaS application services: notifications, usage quota checks, profile, and admin operations."""

from pathlib import Path

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.mailer import send_auth_email
from app.db.saas_repository import SaaSRepository


class NotificationService:
    """In-app notification dispatcher honoring user notification preferences."""

    def __init__(self, repo: SaaSRepository | None = None) -> None:
        self.repo = repo or SaaSRepository()

    async def notify(
        self,
        user_id: str,
        category: str,  # "verification" | "security" | "usage"
        notif_type: str,
        title: str,
        message: str,
        user_email: str | None = None,
        metadata: dict | None = None,
    ) -> None:
        settings = await self.repo.get_user_settings(user_id)
        if category == "verification" and not settings.notify_verification_done:
            return
        if category == "security" and not settings.notify_security_alerts:
            return
        if category == "usage" and not settings.notify_usage_alerts:
            return

        await self.repo.create_notification(
            user_id=user_id,
            notif_type=notif_type,
            title=title,
            message=message,
            metadata=metadata,
        )
        if settings.email_notifications and user_email:
            await send_auth_email(
                recipient_email=user_email,
                subject=f"[VeriLens] {title}",
                body_text=message,
            )


class UsageService:
    """Tracks resource usage and enforces configurable free-tier limits."""

    def __init__(
        self,
        repo: SaaSRepository | None = None,
        notif_service: NotificationService | None = None,
    ) -> None:
        self.repo = repo or SaaSRepository()
        self.notif_service = notif_service or NotificationService(self.repo)

    async def check_analysis_allowed(self, user_id: str) -> None:
        summary = await self.repo.get_usage_summary(user_id)
        if not summary.limits.enforce_limits:
            return
        if summary.daily_analyses >= summary.limits.daily_analyses_limit:
            await self.notif_service.notify(
                user_id,
                "usage",
                "usage_limit_reached",
                "Daily Verification Limit Reached",
                f"You have reached your daily limit of {summary.limits.daily_analyses_limit} analyses.",
            )
            raise AppError(
                "DAILY_USAGE_LIMIT_REACHED",
                f"Daily analysis limit ({summary.limits.daily_analyses_limit}) reached.",
                status_code=429,
            )
        if summary.monthly_analyses >= summary.limits.monthly_analyses_limit:
            raise AppError(
                "MONTHLY_USAGE_LIMIT_REACHED",
                f"Monthly analysis limit ({summary.limits.monthly_analyses_limit}) reached.",
                status_code=429,
            )

    async def check_pdf_upload_allowed(self, user_id: str, new_bytes: int) -> None:
        summary = await self.repo.get_usage_summary(user_id)
        if not summary.limits.enforce_limits:
            return
        if summary.total_pdfs >= summary.limits.max_pdfs:
            raise AppError(
                "PDF_COUNT_LIMIT_REACHED",
                f"Maximum uploaded PDF limit ({summary.limits.max_pdfs}) reached. Delete an unused PDF first.",
                status_code=429,
            )
        max_bytes = summary.limits.max_storage_mb * 1024 * 1024
        if summary.pdf_storage_bytes + new_bytes > max_bytes:
            raise AppError(
                "PDF_STORAGE_LIMIT_REACHED",
                f"Storage limit ({summary.limits.max_storage_mb} MB) exceeded.",
                status_code=413,
            )

    async def record_analysis_completed(
        self, user_id: str, provider: str, model: str, analysis_id: str, user_email: str | None = None
    ) -> None:
        await self.repo.record_usage(
            user_id=user_id,
            event_type="analysis",
            provider=provider,
            model=model,
            status="success",
        )
        await self.notif_service.notify(
            user_id,
            "verification",
            "verification_completed",
            "Verification Completed",
            f"Your analysis completed using {provider}/{model}.",
            user_email=user_email,
            metadata={"analysis_id": analysis_id},
        )
        summary = await self.repo.get_usage_summary(user_id)
        if summary.warnings:
            await self.notif_service.notify(
                user_id,
                "usage",
                "usage_limit_approaching",
                "Usage Limit Approaching",
                summary.warnings[0],
            )

    async def record_analysis_failed(
        self, user_id: str, provider: str, model: str, reason: str
    ) -> None:
        await self.repo.record_usage(
            user_id=user_id,
            event_type="analysis",
            provider=provider,
            model=model,
            status="failed",
        )
        await self.notif_service.notify(
            user_id,
            "verification",
            "verification_failed",
            "Verification Failed",
            reason[:240],
        )


def unlink_files_safely(paths: list[str]) -> None:
    settings = get_settings()
    allowed_roots = [Path(settings.UPLOAD_DIR).resolve(), Path(settings.AVATAR_DIR).resolve()]
    for raw in paths:
        try:
            p = Path(raw).resolve()
            if any(root in p.parents or p == root for root in allowed_roots) and p.exists():
                p.unlink()
        except OSError:
            pass

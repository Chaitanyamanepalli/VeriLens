"""Repositories for SaaS profile, settings, dashboard, notifications, usage, and admin."""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from app.core.config import get_settings
from app.db.database import get_db_connection
from app.schemas.analysis import AnalysisSummaryItem
from app.schemas.common import EvidenceOrigin, GroundingMode
from app.schemas.saas import (
    AdminUserItem,
    NotificationSchema,
    UsageHistoryItem,
    UsageLimitsSchema,
    UsageSummaryResponse,
    UserDashboardResponse,
    UserProfileResponse,
    UserSettingsSchema,
)


class SaaSRepository:
    """Async SQLite repository for user-scoped SaaS data and admin aggregates."""

    def __init__(self, db_path: str | None = None) -> None:
        self.db_path = db_path

    # ---------------- Profile & Settings ----------------
    async def get_profile(self, user_id: str) -> UserProfileResponse | None:
        conn = await get_db_connection(self.db_path)
        try:
            cur = await conn.execute(
                """
                SELECT u.id, u.email, u.full_name, u.role, u.is_active, u.is_verified,
                       u.avatar_path, u.created_at,
                       p.bio, p.organization, p.timezone, p.date_format
                FROM users u
                LEFT JOIN user_profiles p ON p.user_id = u.id
                WHERE u.id = ?
                """,
                (user_id,),
            )
            r = await cur.fetchone()
            if r is None:
                return None
            return UserProfileResponse(
                id=r["id"],
                email=r["email"],
                full_name=r["full_name"],
                role=r["role"],
                is_active=bool(r["is_active"]),
                is_verified=bool(r["is_verified"]),
                avatar_url=f"/api/v1/profile/avatar/{r['id']}" if r["avatar_path"] else None,
                bio=r["bio"] or "",
                organization=r["organization"] or "",
                timezone=r["timezone"] or "UTC",
                date_format=r["date_format"] or "YYYY-MM-DD",
                created_at=datetime.fromisoformat(r["created_at"]),
            )
        finally:
            await conn.close()

    async def update_profile(
        self,
        user_id: str,
        full_name: str | None = None,
        bio: str | None = None,
        organization: str | None = None,
        tz: str | None = None,
        date_format: str | None = None,
    ) -> None:
        now = datetime.now(timezone.utc).isoformat()
        conn = await get_db_connection(self.db_path)
        try:
            if full_name is not None:
                await conn.execute(
                    "UPDATE users SET full_name = ?, updated_at = ? WHERE id = ?",
                    (full_name.strip(), now, user_id),
                )
            await conn.execute(
                """
                INSERT INTO user_profiles (user_id, bio, organization, timezone, date_format, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    bio = COALESCE(?, user_profiles.bio),
                    organization = COALESCE(?, user_profiles.organization),
                    timezone = COALESCE(?, user_profiles.timezone),
                    date_format = COALESCE(?, user_profiles.date_format),
                    updated_at = ?
                """,
                (
                    user_id,
                    bio or "",
                    organization or "",
                    tz or "UTC",
                    date_format or "YYYY-MM-DD",
                    now,
                    bio,
                    organization,
                    tz,
                    date_format,
                    now,
                ),
            )
            await conn.commit()
        finally:
            await conn.close()

    async def update_user_email(self, user_id: str, new_email: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        conn = await get_db_connection(self.db_path)
        try:
            await conn.execute(
                "UPDATE users SET email = ?, is_verified = 0, updated_at = ? WHERE id = ?",
                (new_email.strip().lower(), now, user_id),
            )
            await conn.commit()
        finally:
            await conn.close()

    async def update_user_password(
        self, user_id: str, new_password_hash: str, keep_session_id: str | None = None
    ) -> None:
        now = datetime.now(timezone.utc).isoformat()
        conn = await get_db_connection(self.db_path)
        try:
            await conn.execute(
                "UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?",
                (new_password_hash, now, user_id),
            )
            if keep_session_id:
                await conn.execute(
                    "UPDATE user_sessions SET is_revoked = 1 WHERE user_id = ? AND id != ?",
                    (user_id, keep_session_id),
                )
                await conn.execute(
                    "UPDATE refresh_tokens SET is_revoked = 1 WHERE user_id = ? AND session_id != ?",
                    (user_id, keep_session_id),
                )
            else:
                await conn.execute(
                    "UPDATE user_sessions SET is_revoked = 1 WHERE user_id = ?", (user_id,)
                )
                await conn.execute(
                    "UPDATE refresh_tokens SET is_revoked = 1 WHERE user_id = ?", (user_id,)
                )
            await conn.commit()
        finally:
            await conn.close()

    async def set_avatar_path(self, user_id: str, path: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        conn = await get_db_connection(self.db_path)
        try:
            await conn.execute(
                "UPDATE users SET avatar_path = ?, updated_at = ? WHERE id = ?",
                (path, now, user_id),
            )
            await conn.commit()
        finally:
            await conn.close()

    async def get_avatar_path(self, user_id: str) -> str | None:
        conn = await get_db_connection(self.db_path)
        try:
            cur = await conn.execute("SELECT avatar_path FROM users WHERE id = ?", (user_id,))
            row = await cur.fetchone()
            return row["avatar_path"] if row else None
        finally:
            await conn.close()

    async def get_user_settings(self, user_id: str) -> UserSettingsSchema:
        conn = await get_db_connection(self.db_path)
        try:
            cur = await conn.execute("SELECT * FROM user_settings WHERE user_id = ?", (user_id,))
            r = await cur.fetchone()
            if r is None:
                return UserSettingsSchema()
            return UserSettingsSchema(
                default_provider=r["default_provider"],
                default_generator_model=r["default_generator_model"],
                default_verifier_model=r["default_verifier_model"],
                default_mode=r["default_mode"] or "web",
                display_density=r["display_density"] or "comfortable",
                notify_verification_done=bool(r["notify_verification_done"]),
                notify_security_alerts=bool(r["notify_security_alerts"]),
                notify_usage_alerts=bool(r["notify_usage_alerts"]),
                email_notifications=bool(r["email_notifications"]),
                retention_days=r["retention_days"] or 0,
            )
        finally:
            await conn.close()

    async def update_user_settings(
        self, user_id: str, data: UserSettingsSchema
    ) -> UserSettingsSchema:
        now = datetime.now(timezone.utc).isoformat()
        conn = await get_db_connection(self.db_path)
        try:
            await conn.execute(
                """
                INSERT INTO user_settings (
                    user_id, default_provider, default_generator_model, default_verifier_model,
                    default_mode, display_density, notify_verification_done, notify_security_alerts,
                    notify_usage_alerts, email_notifications, retention_days, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    default_provider = excluded.default_provider,
                    default_generator_model = excluded.default_generator_model,
                    default_verifier_model = excluded.default_verifier_model,
                    default_mode = excluded.default_mode,
                    display_density = excluded.display_density,
                    notify_verification_done = excluded.notify_verification_done,
                    notify_security_alerts = excluded.notify_security_alerts,
                    notify_usage_alerts = excluded.notify_usage_alerts,
                    email_notifications = excluded.email_notifications,
                    retention_days = excluded.retention_days,
                    updated_at = excluded.updated_at
                """,
                (
                    user_id,
                    data.default_provider,
                    data.default_generator_model,
                    data.default_verifier_model,
                    data.default_mode,
                    data.display_density,
                    1 if data.notify_verification_done else 0,
                    1 if data.notify_security_alerts else 0,
                    1 if data.notify_usage_alerts else 0,
                    1 if data.email_notifications else 0,
                    data.retention_days,
                    now,
                ),
            )
            await conn.commit()
            return data
        finally:
            await conn.close()

    async def delete_user_and_owned_data(self, user_id: str) -> list[str]:
        """Delete user, owned analyses, owned documents, and return file paths to unlink."""
        conn = await get_db_connection(self.db_path)
        files_to_remove: list[str] = []
        try:
            cur_docs = await conn.execute(
                "SELECT file_path FROM documents WHERE owner_id = ?", (user_id,)
            )
            for row in await cur_docs.fetchall():
                if row["file_path"]:
                    files_to_remove.append(row["file_path"])
            cur_avatar = await conn.execute(
                "SELECT avatar_path FROM users WHERE id = ?", (user_id,)
            )
            av_row = await cur_avatar.fetchone()
            if av_row and av_row["avatar_path"]:
                files_to_remove.append(av_row["avatar_path"])

            await conn.execute("DELETE FROM documents WHERE owner_id = ?", (user_id,))
            await conn.execute("DELETE FROM analyses WHERE owner_id = ?", (user_id,))
            await conn.execute("DELETE FROM evaluation_runs WHERE owner_id = ?", (user_id,))
            await conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
            await conn.commit()
            return files_to_remove
        except Exception:
            await conn.rollback()
            raise
        finally:
            await conn.close()

    async def export_user_data(self, user_id: str) -> dict[str, Any]:
        profile = await self.get_profile(user_id)
        settings = await self.get_user_settings(user_id)
        conn = await get_db_connection(self.db_path)
        try:
            cur_a = await conn.execute(
                "SELECT id, prompt, title, mode, provider, model, overall_trust_score, created_at FROM analyses WHERE owner_id = ? ORDER BY created_at DESC",
                (user_id,),
            )
            analyses = [dict(r) for r in await cur_a.fetchall()]
            cur_d = await conn.execute(
                "SELECT id, filename, page_count, chunk_count, file_size_bytes, created_at FROM documents WHERE owner_id = ? ORDER BY created_at DESC",
                (user_id,),
            )
            documents = [dict(r) for r in await cur_d.fetchall()]
            return {
                "exported_at": datetime.now(timezone.utc).isoformat(),
                "profile": profile.model_dump(mode="json") if profile else None,
                "settings": settings.model_dump(mode="json"),
                "analyses": analyses,
                "documents": documents,
            }
        finally:
            await conn.close()

    # ---------------- Notifications ----------------
    async def create_notification(
        self,
        user_id: str,
        notif_type: str,
        title: str,
        message: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        conn = await get_db_connection(self.db_path)
        try:
            await conn.execute(
                """
                INSERT INTO notifications (id, user_id, type, title, message, is_read, metadata_json, created_at)
                VALUES (?, ?, ?, ?, ?, 0, ?, ?)
                """,
                (
                    str(uuid4()),
                    user_id,
                    notif_type,
                    title[:140],
                    message[:400],
                    json.dumps(metadata or {}),
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
            await conn.commit()
        finally:
            await conn.close()

    async def list_notifications(self, user_id: str, limit: int = 50) -> tuple[int, list[NotificationSchema]]:
        conn = await get_db_connection(self.db_path)
        try:
            cur_unread = await conn.execute(
                "SELECT COUNT(*) AS cnt FROM notifications WHERE user_id = ? AND is_read = 0",
                (user_id,),
            )
            unread_count = (await cur_unread.fetchone())["cnt"]
            cur = await conn.execute(
                "SELECT * FROM notifications WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
                (user_id, limit),
            )
            rows = await cur.fetchall()
            items = [
                NotificationSchema(
                    id=r["id"],
                    type=r["type"],
                    title=r["title"],
                    message=r["message"],
                    is_read=bool(r["is_read"]),
                    metadata=json.loads(r["metadata_json"]),
                    created_at=datetime.fromisoformat(r["created_at"]),
                )
                for r in rows
            ]
            return unread_count, items
        finally:
            await conn.close()

    async def mark_notification_read(self, user_id: str, notif_id: str) -> bool:
        conn = await get_db_connection(self.db_path)
        try:
            cur = await conn.execute(
                "UPDATE notifications SET is_read = 1 WHERE id = ? AND user_id = ?",
                (notif_id, user_id),
            )
            await conn.commit()
            return cur.rowcount > 0
        finally:
            await conn.close()

    async def mark_all_notifications_read(self, user_id: str) -> None:
        conn = await get_db_connection(self.db_path)
        try:
            await conn.execute("UPDATE notifications SET is_read = 1 WHERE user_id = ?", (user_id,))
            await conn.commit()
        finally:
            await conn.close()

    async def delete_notification(self, user_id: str, notif_id: str) -> bool:
        conn = await get_db_connection(self.db_path)
        try:
            cur = await conn.execute(
                "DELETE FROM notifications WHERE id = ? AND user_id = ?", (notif_id, user_id)
            )
            await conn.commit()
            return cur.rowcount > 0
        finally:
            await conn.close()

    # ---------------- Usage Management ----------------
    async def record_usage(
        self,
        user_id: str,
        event_type: str,
        provider: str = "",
        model: str = "",
        storage_bytes_delta: int = 0,
        status: str = "success",
    ) -> None:
        conn = await get_db_connection(self.db_path)
        try:
            await conn.execute(
                """
                INSERT INTO usage_records
                (id, user_id, event_type, provider, model, storage_bytes_delta, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(uuid4()),
                    user_id,
                    event_type,
                    provider,
                    model,
                    storage_bytes_delta,
                    status,
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
            await conn.commit()
        finally:
            await conn.close()

    async def get_usage_summary(self, user_id: str) -> UsageSummaryResponse:
        settings = get_settings()
        now = datetime.now(timezone.utc)
        day_start = now.replace(hour=0, minute=0, second=0, microsecond=0).isoformat()
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0).isoformat()

        conn = await get_db_connection(self.db_path)
        try:
            total_a = (
                await (
                    await conn.execute(
                        "SELECT COUNT(*) FROM analyses WHERE owner_id = ?", (user_id,)
                    )
                ).fetchone()
            )[0]
            daily_a = (
                await (
                    await conn.execute(
                        "SELECT COUNT(*) FROM usage_records WHERE user_id = ? AND event_type = 'analysis' AND status = 'success' AND created_at >= ?",
                        (user_id, day_start),
                    )
                ).fetchone()
            )[0]
            monthly_a = (
                await (
                    await conn.execute(
                        "SELECT COUNT(*) FROM usage_records WHERE user_id = ? AND event_type = 'analysis' AND status = 'success' AND created_at >= ?",
                        (user_id, month_start),
                    )
                ).fetchone()
            )[0]
            failed_a = (
                await (
                    await conn.execute(
                        "SELECT COUNT(*) FROM usage_records WHERE user_id = ? AND event_type = 'analysis' AND status = 'failed'",
                        (user_id,),
                    )
                ).fetchone()
            )[0]

            doc_row = await (
                await conn.execute(
                    "SELECT COUNT(*) AS cnt, COALESCE(SUM(file_size_bytes), 0) AS total_bytes FROM documents WHERE owner_id = ?",
                    (user_id,),
                )
            ).fetchone()
            total_pdfs = doc_row["cnt"]
            storage_bytes = doc_row["total_bytes"]

            prov_rows = await (
                await conn.execute(
                    "SELECT provider, model, COUNT(*) AS cnt FROM analyses WHERE owner_id = ? GROUP BY provider, model",
                    (user_id,),
                )
            ).fetchall()
            provider_usage = {f"{r['provider']}/{r['model']}": r["cnt"] for r in prov_rows}

            hist_rows = await (
                await conn.execute(
                    "SELECT * FROM usage_records WHERE user_id = ? ORDER BY created_at DESC LIMIT 40",
                    (user_id,),
                )
            ).fetchall()
            history = [
                UsageHistoryItem(
                    id=r["id"],
                    event_type=r["event_type"],
                    provider=r["provider"],
                    model=r["model"],
                    storage_bytes_delta=r["storage_bytes_delta"],
                    status=r["status"],
                    created_at=datetime.fromisoformat(r["created_at"]),
                )
                for r in hist_rows
            ]

            limits = UsageLimitsSchema(
                enforce_limits=settings.ENFORCE_USAGE_LIMITS,
                daily_analyses_limit=settings.FREE_DAILY_ANALYSES_LIMIT,
                monthly_analyses_limit=settings.FREE_MONTHLY_ANALYSES_LIMIT,
                max_pdfs=settings.FREE_MAX_PDFS,
                max_storage_mb=settings.FREE_MAX_STORAGE_MB,
            )

            warnings: list[str] = []
            if daily_a >= max(1, int(limits.daily_analyses_limit * 0.8)):
                warnings.append(
                    f"Daily verification usage ({daily_a}/{limits.daily_analyses_limit}) is approaching your limit."
                )
            if monthly_a >= max(1, int(limits.monthly_analyses_limit * 0.8)):
                warnings.append(
                    f"Monthly verification usage ({monthly_a}/{limits.monthly_analyses_limit}) is approaching your limit."
                )
            if total_pdfs >= max(1, int(limits.max_pdfs * 0.8)):
                warnings.append(
                    f"PDF upload count ({total_pdfs}/{limits.max_pdfs}) is approaching your limit."
                )

            return UsageSummaryResponse(
                total_analyses=total_a,
                daily_analyses=daily_a,
                monthly_analyses=monthly_a,
                total_pdfs=total_pdfs,
                pdf_storage_bytes=storage_bytes,
                failed_analyses=failed_a,
                provider_usage=provider_usage,
                limits=limits,
                warnings=warnings,
                history=history,
            )
        finally:
            await conn.close()

    # ---------------- User Dashboard ----------------
    async def get_user_dashboard(self, user_id: str) -> UserDashboardResponse:
        settings = get_settings()
        month_start = datetime.now(timezone.utc).replace(
            day=1, hour=0, minute=0, second=0, microsecond=0
        ).isoformat()
        conn = await get_db_connection(self.db_path)
        try:
            rows = await (
                await conn.execute(
                    """
                    SELECT id, prompt, title, is_favorite, mode, provider, model, evidence_origin,
                           overall_trust_score, verified_count, uncertain_count, hallucinated_count,
                           total_duration_ms, created_at
                    FROM analyses
                    WHERE owner_id = ?
                    ORDER BY created_at DESC
                    """,
                    (user_id,),
                )
            ).fetchall()

            total_verifications = len(rows)
            total_claims = sum(
                r["verified_count"] + r["uncertain_count"] + r["hallucinated_count"] for r in rows
            )
            avg_trust = (
                round(sum(r["overall_trust_score"] for r in rows) / total_verifications, 1)
                if total_verifications
                else 0.0
            )
            contradicted = sum(r["hallucinated_count"] for r in rows)
            pdfs = (
                await (
                    await conn.execute(
                        "SELECT COUNT(*) FROM documents WHERE owner_id = ?", (user_id,)
                    )
                ).fetchone()
            )[0]
            usage_month = (
                await (
                    await conn.execute(
                        "SELECT COUNT(*) FROM analyses WHERE owner_id = ? AND created_at >= ?",
                        (user_id, month_start),
                    )
                ).fetchone()
            )[0]

            recent = [
                AnalysisSummaryItem(
                    analysis_id=r["id"],
                    prompt=r["prompt"],
                    title=r["title"],
                    is_favorite=bool(r["is_favorite"]),
                    mode=GroundingMode(r["mode"]),
                    provider=r["provider"],
                    model=r["model"],
                    evidence_origin=EvidenceOrigin(r["evidence_origin"]),
                    overall_trust_score=r["overall_trust_score"],
                    verified_count=r["verified_count"],
                    uncertain_count=r["uncertain_count"],
                    hallucinated_count=r["hallucinated_count"],
                    total_claims=r["verified_count"] + r["uncertain_count"] + r["hallucinated_count"],
                    total_duration_ms=r["total_duration_ms"],
                    created_at=datetime.fromisoformat(r["created_at"]),
                )
                for r in rows[:6]
            ]

            by_date: dict[str, int] = {}
            for r in rows:
                day = r["created_at"][:10]
                by_date[day] = by_date.get(day, 0) + 1
            activity_over_time = [
                {"date": d, "count": cnt} for d, cnt in sorted(by_date.items())[-14:]
            ]

            verdict_distribution = {
                "verified": sum(r["verified_count"] for r in rows),
                "uncertain": sum(r["uncertain_count"] for r in rows),
                "hallucinated": contradicted,
            }
            trust_score_trend = [
                {
                    "label": (r["title"] or f"#{idx + 1}")[:18],
                    "trust_score": r["overall_trust_score"],
                }
                for idx, r in enumerate(reversed(rows[:12]))
            ]
            mode_distribution = {
                "web": sum(1 for r in rows if r["mode"] == "web"),
                "pdf": sum(1 for r in rows if r["mode"] == "pdf"),
            }

            return UserDashboardResponse(
                total_verifications=total_verifications,
                total_claims_checked=total_claims,
                average_trust_score=avg_trust,
                contradicted_claims_detected=contradicted,
                total_pdfs_uploaded=pdfs,
                usage_this_month=usage_month,
                monthly_limit=settings.FREE_MONTHLY_ANALYSES_LIMIT,
                recent_activity=recent,
                activity_over_time=activity_over_time,
                verdict_distribution=verdict_distribution,
                trust_score_trend=trust_score_trend,
                mode_distribution=mode_distribution,
            )
        finally:
            await conn.close()

    # ---------------- Admin ----------------
    async def list_admin_users(
        self, search: str = "", status_filter: str = "all"
    ) -> list[AdminUserItem]:
        conn = await get_db_connection(self.db_path)
        try:
            query = """
                SELECT u.id, u.email, u.full_name, u.role, u.is_active, u.is_verified, u.created_at,
                       (SELECT COUNT(*) FROM analyses a WHERE a.owner_id = u.id) AS analyses_count,
                       (SELECT COUNT(*) FROM documents d WHERE d.owner_id = u.id) AS pdfs_count
                FROM users u
                WHERE 1=1
            """
            params: list[Any] = []
            if search.strip():
                query += " AND (lower(u.email) LIKE ? OR lower(u.full_name) LIKE ?)"
                like = f"%{search.strip().lower()}%"
                params.extend([like, like])
            if status_filter == "active":
                query += " AND u.is_active = 1"
            elif status_filter == "inactive":
                query += " AND u.is_active = 0"
            elif status_filter == "unverified":
                query += " AND u.is_verified = 0"
            query += " ORDER BY u.created_at DESC LIMIT 200"

            rows = await (await conn.execute(query, params)).fetchall()
            return [
                AdminUserItem(
                    id=r["id"],
                    email=r["email"],
                    full_name=r["full_name"],
                    role=r["role"],
                    is_active=bool(r["is_active"]),
                    is_verified=bool(r["is_verified"]),
                    analyses_count=r["analyses_count"],
                    pdfs_count=r["pdfs_count"],
                    created_at=datetime.fromisoformat(r["created_at"]),
                )
                for r in rows
            ]
        finally:
            await conn.close()

    async def admin_update_user(
        self,
        target_user_id: str,
        role: str | None = None,
        is_active: bool | None = None,
        is_verified: bool | None = None,
    ) -> bool:
        now = datetime.now(timezone.utc).isoformat()
        conn = await get_db_connection(self.db_path)
        try:
            sets: list[str] = ["updated_at = ?"]
            params: list[Any] = [now]
            if role is not None:
                sets.append("role = ?")
                params.append(role)
            if is_active is not None:
                sets.append("is_active = ?")
                params.append(1 if is_active else 0)
            if is_verified is not None:
                sets.append("is_verified = ?")
                params.append(1 if is_verified else 0)
            params.append(target_user_id)
            cur = await conn.execute(
                f"UPDATE users SET {', '.join(sets)} WHERE id = ?", params
            )
            if is_active is False:
                await conn.execute(
                    "UPDATE user_sessions SET is_revoked = 1 WHERE user_id = ?", (target_user_id,)
                )
                await conn.execute(
                    "UPDATE refresh_tokens SET is_revoked = 1 WHERE user_id = ?", (target_user_id,)
                )
            await conn.commit()
            return cur.rowcount > 0
        finally:
            await conn.close()

    async def get_admin_aggregates(self) -> dict[str, Any]:
        conn = await get_db_connection(self.db_path)
        try:
            u_row = await (
                await conn.execute(
                    "SELECT COUNT(*) AS total, SUM(CASE WHEN is_active=1 THEN 1 ELSE 0 END) AS active FROM users"
                )
            ).fetchone()
            a_row = await (
                await conn.execute(
                    """
                    SELECT COUNT(*) AS total_a,
                           COALESCE(SUM(verified_count + uncertain_count + hallucinated_count), 0) AS total_c,
                           COALESCE(SUM(verification_error_count), 0) AS partial_errs
                    FROM analyses
                    """
                )
            ).fetchone()
            d_row = await (
                await conn.execute(
                    "SELECT COUNT(*) AS total_d, COALESCE(SUM(file_size_bytes), 0) AS bytes FROM documents"
                )
            ).fetchone()
            f_row = await (
                await conn.execute(
                    "SELECT COUNT(*) AS failed FROM usage_records WHERE event_type='analysis' AND status='failed'"
                )
            ).fetchone()
            prov_rows = await (
                await conn.execute(
                    "SELECT provider, model, COUNT(*) AS cnt FROM analyses GROUP BY provider, model"
                )
            ).fetchall()
            audit_rows = await (
                await conn.execute(
                    "SELECT id, actor_user_id, action, resource_type, resource_id, ip_address, created_at FROM audit_logs ORDER BY created_at DESC LIMIT 30"
                )
            ).fetchall()
            return {
                "total_users": u_row["total"] or 0,
                "active_users": u_row["active"] or 0,
                "total_analyses": a_row["total_a"] or 0,
                "total_claims_checked": a_row["total_c"] or 0,
                "partial_claim_errors": a_row["partial_errs"] or 0,
                "total_pdfs_uploaded": d_row["total_d"] or 0,
                "total_storage_bytes": d_row["bytes"] or 0,
                "failed_analyses": f_row["failed"] or 0,
                "provider_usage": {f"{r['provider']}/{r['model']}": r["cnt"] for r in prov_rows},
                "recent_audit_logs": [dict(r) for r in audit_rows],
            }
        finally:
            await conn.close()

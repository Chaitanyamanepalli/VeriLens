"""Repository for users, sessions, refresh tokens, verification/reset tokens, and audit logs."""

import json
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from app.db.database import get_db_connection
from app.schemas.auth import UserPublicSchema


def _row_to_user_public(row: Any) -> UserPublicSchema:
    avatar_url = f"/api/v1/profile/avatar/{row['id']}" if row["avatar_path"] else None
    return UserPublicSchema(
        id=row["id"],
        email=row["email"],
        full_name=row["full_name"],
        role=row["role"],
        is_active=bool(row["is_active"]),
        is_verified=bool(row["is_verified"]),
        avatar_url=avatar_url,
        created_at=datetime.fromisoformat(row["created_at"]),
    )


class AuthRepository:
    """Async SQLite data access for authentication and session lifecycle."""

    def __init__(self, db_path: str | None = None) -> None:
        self.db_path = db_path

    async def get_user_by_email(self, email: str) -> dict[str, Any] | None:
        conn = await get_db_connection(self.db_path)
        try:
            cur = await conn.execute(
                "SELECT * FROM users WHERE lower(email) = lower(?)", (email.strip(),)
            )
            row = await cur.fetchone()
            return dict(row) if row else None
        finally:
            await conn.close()

    async def get_user_by_id(self, user_id: str) -> dict[str, Any] | None:
        conn = await get_db_connection(self.db_path)
        try:
            cur = await conn.execute("SELECT * FROM users WHERE id = ?", (user_id,))
            row = await cur.fetchone()
            return dict(row) if row else None
        finally:
            await conn.close()

    async def get_public_user(self, user_id: str) -> UserPublicSchema | None:
        row = await self.get_user_by_id(user_id)
        return _row_to_user_public(row) if row else None

    async def create_user(
        self,
        email: str,
        password_hash: str,
        full_name: str,
        role: str = "user",
        is_verified: bool = False,
        terms_accepted: bool = True,
    ) -> UserPublicSchema:
        uid = str(uuid4())
        now = datetime.now(timezone.utc).isoformat()
        clean_email = email.strip().lower()
        conn = await get_db_connection(self.db_path)
        try:
            await conn.execute(
                """
                INSERT INTO users (
                    id, email, password_hash, full_name, role, is_active, is_verified,
                    avatar_path, terms_accepted_at, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, 1, ?, NULL, ?, ?, ?)
                """,
                (
                    uid,
                    clean_email,
                    password_hash,
                    full_name.strip(),
                    role,
                    1 if is_verified else 0,
                    now if terms_accepted else None,
                    now,
                    now,
                ),
            )
            await conn.execute(
                """
                INSERT INTO user_profiles (user_id, bio, organization, timezone, date_format, updated_at)
                VALUES (?, '', '', 'UTC', 'YYYY-MM-DD', ?)
                """,
                (uid, now),
            )
            await conn.execute(
                """
                INSERT INTO user_settings (
                    user_id, default_mode, display_density, notify_verification_done,
                    notify_security_alerts, notify_usage_alerts, email_notifications,
                    retention_days, updated_at
                ) VALUES (?, 'web', 'comfortable', 1, 1, 1, 0, 0, ?)
                """,
                (uid, now),
            )
            await conn.commit()
        except Exception:
            await conn.rollback()
            raise
        finally:
            await conn.close()

        created = await self.get_public_user(uid)
        assert created is not None
        return created

    async def create_session_and_refresh_token(
        self,
        user_id: str,
        token_hash: str,
        expires_at: datetime,
        user_agent: str = "",
        ip_address: str = "",
    ) -> tuple[str, str]:
        session_id = str(uuid4())
        token_id = str(uuid4())
        family_id = str(uuid4())
        now = datetime.now(timezone.utc).isoformat()
        exp_iso = expires_at.isoformat()

        conn = await get_db_connection(self.db_path)
        try:
            await conn.execute(
                """
                INSERT INTO user_sessions
                (id, user_id, user_agent, ip_address, is_revoked, created_at, last_active_at, expires_at)
                VALUES (?, ?, ?, ?, 0, ?, ?, ?)
                """,
                (session_id, user_id, user_agent[:250], ip_address[:64], now, now, exp_iso),
            )
            await conn.execute(
                """
                INSERT INTO refresh_tokens
                (id, session_id, user_id, token_hash, family_id, is_revoked, replaced_by_id, expires_at, created_at)
                VALUES (?, ?, ?, ?, ?, 0, NULL, ?, ?)
                """,
                (token_id, session_id, user_id, token_hash, family_id, exp_iso, now),
            )
            await conn.commit()
            return session_id, token_id
        except Exception:
            await conn.rollback()
            raise
        finally:
            await conn.close()

    async def get_refresh_token_record(self, token_hash: str) -> dict[str, Any] | None:
        conn = await get_db_connection(self.db_path)
        try:
            cur = await conn.execute(
                """
                SELECT rt.*, us.is_revoked AS session_revoked
                FROM refresh_tokens rt
                JOIN user_sessions us ON us.id = rt.session_id
                WHERE rt.token_hash = ?
                """,
                (token_hash,),
            )
            row = await cur.fetchone()
            return dict(row) if row else None
        finally:
            await conn.close()

    async def rotate_refresh_token(
        self,
        old_token_id: str,
        session_id: str,
        user_id: str,
        family_id: str,
        new_token_hash: str,
        new_expires_at: datetime,
    ) -> str:
        new_token_id = str(uuid4())
        now = datetime.now(timezone.utc).isoformat()
        exp_iso = new_expires_at.isoformat()
        conn = await get_db_connection(self.db_path)
        try:
            await conn.execute(
                "UPDATE refresh_tokens SET is_revoked = 1, replaced_by_id = ? WHERE id = ?",
                (new_token_id, old_token_id),
            )
            await conn.execute(
                """
                INSERT INTO refresh_tokens
                (id, session_id, user_id, token_hash, family_id, is_revoked, replaced_by_id, expires_at, created_at)
                VALUES (?, ?, ?, ?, ?, 0, NULL, ?, ?)
                """,
                (new_token_id, session_id, user_id, new_token_hash, family_id, exp_iso, now),
            )
            await conn.execute(
                "UPDATE user_sessions SET last_active_at = ? WHERE id = ?",
                (now, session_id),
            )
            await conn.commit()
            return new_token_id
        except Exception:
            await conn.rollback()
            raise
        finally:
            await conn.close()

    async def revoke_token_family(self, family_id: str, session_id: str) -> None:
        conn = await get_db_connection(self.db_path)
        try:
            await conn.execute(
                "UPDATE refresh_tokens SET is_revoked = 1 WHERE family_id = ?", (family_id,)
            )
            await conn.execute(
                "UPDATE user_sessions SET is_revoked = 1 WHERE id = ?", (session_id,)
            )
            await conn.commit()
        finally:
            await conn.close()

    async def revoke_session(self, session_id: str, user_id: str | None = None) -> bool:
        conn = await get_db_connection(self.db_path)
        try:
            if user_id:
                cur = await conn.execute(
                    "UPDATE user_sessions SET is_revoked = 1 WHERE id = ? AND user_id = ?",
                    (session_id, user_id),
                )
            else:
                cur = await conn.execute(
                    "UPDATE user_sessions SET is_revoked = 1 WHERE id = ?", (session_id,)
                )
            await conn.execute(
                "UPDATE refresh_tokens SET is_revoked = 1 WHERE session_id = ?", (session_id,)
            )
            await conn.commit()
            return cur.rowcount > 0
        finally:
            await conn.close()

    async def revoke_all_user_sessions(self, user_id: str) -> None:
        conn = await get_db_connection(self.db_path)
        try:
            await conn.execute(
                "UPDATE user_sessions SET is_revoked = 1 WHERE user_id = ?", (user_id,)
            )
            await conn.execute(
                "UPDATE refresh_tokens SET is_revoked = 1 WHERE user_id = ?", (user_id,)
            )
            await conn.commit()
        finally:
            await conn.close()

    async def is_session_active(self, session_id: str) -> bool:
        conn = await get_db_connection(self.db_path)
        try:
            cur = await conn.execute(
                "SELECT is_revoked, expires_at FROM user_sessions WHERE id = ?",
                (session_id,),
            )
            row = await cur.fetchone()
            if row is None or bool(row["is_revoked"]):
                return False
            return datetime.fromisoformat(row["expires_at"]) > datetime.now(timezone.utc)
        finally:
            await conn.close()

    async def list_user_sessions(self, user_id: str) -> list[dict[str, Any]]:
        conn = await get_db_connection(self.db_path)
        try:
            cur = await conn.execute(
                """
                SELECT id, user_agent, ip_address, is_revoked, created_at, last_active_at, expires_at
                FROM user_sessions
                WHERE user_id = ?
                ORDER BY last_active_at DESC
                LIMIT 25
                """,
                (user_id,),
            )
            return [dict(r) for r in await cur.fetchall()]
        finally:
            await conn.close()

    async def create_email_verification_token(
        self, user_id: str, token_hash: str, expires_at: datetime, pending_email: str | None = None
    ) -> None:
        tid = str(uuid4())
        now = datetime.now(timezone.utc).isoformat()
        conn = await get_db_connection(self.db_path)
        try:
            await conn.execute(
                """
                INSERT INTO email_verification_tokens
                (id, user_id, pending_email, token_hash, expires_at, used_at, created_at)
                VALUES (?, ?, ?, ?, ?, NULL, ?)
                """,
                (tid, user_id, pending_email, token_hash, expires_at.isoformat(), now),
            )
            await conn.commit()
        finally:
            await conn.close()

    async def consume_email_verification_token(self, token_hash: str) -> dict[str, Any] | None:
        conn = await get_db_connection(self.db_path)
        try:
            cur = await conn.execute(
                "SELECT * FROM email_verification_tokens WHERE token_hash = ?", (token_hash,)
            )
            row = await cur.fetchone()
            if row is None or row["used_at"] is not None:
                return None
            if datetime.fromisoformat(row["expires_at"]) <= datetime.now(timezone.utc):
                return None
            now = datetime.now(timezone.utc).isoformat()
            await conn.execute(
                "UPDATE email_verification_tokens SET used_at = ? WHERE id = ?", (now, row["id"])
            )
            if row["pending_email"]:
                await conn.execute(
                    "UPDATE users SET email = ?, is_verified = 1, updated_at = ? WHERE id = ?",
                    (row["pending_email"], now, row["user_id"]),
                )
            else:
                await conn.execute(
                    "UPDATE users SET is_verified = 1, updated_at = ? WHERE id = ?",
                    (now, row["user_id"]),
                )
            await conn.commit()
            return dict(row)
        except Exception:
            await conn.rollback()
            raise
        finally:
            await conn.close()

    async def create_password_reset_token(
        self, user_id: str, token_hash: str, expires_at: datetime
    ) -> None:
        tid = str(uuid4())
        now = datetime.now(timezone.utc).isoformat()
        conn = await get_db_connection(self.db_path)
        try:
            await conn.execute(
                """
                INSERT INTO password_reset_tokens
                (id, user_id, token_hash, expires_at, used_at, created_at)
                VALUES (?, ?, ?, ?, NULL, ?)
                """,
                (tid, user_id, token_hash, expires_at.isoformat(), now),
            )
            await conn.commit()
        finally:
            await conn.close()

    async def consume_password_reset_token(
        self, token_hash: str, new_password_hash: str
    ) -> str | None:
        conn = await get_db_connection(self.db_path)
        try:
            cur = await conn.execute(
                "SELECT * FROM password_reset_tokens WHERE token_hash = ?", (token_hash,)
            )
            row = await cur.fetchone()
            if row is None or row["used_at"] is not None:
                return None
            if datetime.fromisoformat(row["expires_at"]) <= datetime.now(timezone.utc):
                return None
            now = datetime.now(timezone.utc).isoformat()
            user_id = row["user_id"]
            await conn.execute(
                "UPDATE password_reset_tokens SET used_at = ? WHERE id = ?", (now, row["id"])
            )
            await conn.execute(
                "UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?",
                (new_password_hash, now, user_id),
            )
            await conn.execute(
                "UPDATE user_sessions SET is_revoked = 1 WHERE user_id = ?", (user_id,)
            )
            await conn.execute(
                "UPDATE refresh_tokens SET is_revoked = 1 WHERE user_id = ?", (user_id,)
            )
            await conn.commit()
            return user_id
        except Exception:
            await conn.rollback()
            raise
        finally:
            await conn.close()

    async def write_audit_log(
        self,
        action: str,
        actor_user_id: str | None = None,
        resource_type: str = "",
        resource_id: str = "",
        ip_address: str = "",
        details: dict[str, Any] | None = None,
    ) -> None:
        conn = await get_db_connection(self.db_path)
        try:
            await conn.execute(
                """
                INSERT INTO audit_logs
                (id, actor_user_id, action, resource_type, resource_id, ip_address, details_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(uuid4()),
                    actor_user_id,
                    action,
                    resource_type,
                    resource_id,
                    ip_address[:64],
                    json.dumps(details or {}),
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
            await conn.commit()
        finally:
            await conn.close()

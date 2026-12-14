"""Authentication service handling signup, signin, token rotation, verification, and password reset."""

from datetime import datetime, timedelta, timezone

from app.core.auth_security import (
    create_access_token,
    generate_opaque_token,
    hash_password,
    hash_token,
    validate_password_strength,
    verify_password,
)
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.logging import logger
from app.core.mailer import send_auth_email
from app.db.auth_repository import AuthRepository
from app.schemas.auth import (
    AuthTokenResponse,
    GenericMessageResponse,
    SessionItemSchema,
    SignInRequest,
    SignUpRequest,
)


class AuthService:
    """Coordinates user registration, authentication, session management, and security auditing."""

    def __init__(self, repo: AuthRepository | None = None) -> None:
        self.settings = get_settings()
        self.repo = repo or AuthRepository()

    async def signup(
        self,
        req: SignUpRequest,
        user_agent: str = "",
        ip_address: str = "",
    ) -> tuple[AuthTokenResponse, str, datetime]:
        validate_password_strength(req.password)
        existing = await self.repo.get_user_by_email(req.email)
        if existing is not None:
            raise AppError(
                "EMAIL_ALREADY_REGISTERED",
                "An account with this email address already exists.",
                status_code=409,
            )

        pw_hash = hash_password(req.password)
        user = await self.repo.create_user(
            email=req.email,
            password_hash=pw_hash,
            full_name=req.full_name,
            role="user",
            is_verified=False,
            terms_accepted=req.accept_terms,
        )

        raw_verify_token = generate_opaque_token()
        verify_exp = datetime.now(timezone.utc) + timedelta(
            hours=self.settings.EMAIL_VERIFICATION_EXPIRE_HOURS
        )
        await self.repo.create_email_verification_token(
            user_id=user.id,
            token_hash=hash_token(raw_verify_token),
            expires_at=verify_exp,
        )
        verify_url = f"{self.settings.cors_origins[0]}/verify-email?token={raw_verify_token}"
        mail_res = await send_auth_email(
            recipient_email=str(user.email),
            subject="Verify your VeriLens account",
            body_text=f"Welcome to VeriLens!\n\nVerify your email by opening:\n{verify_url}\n",
            dev_action_url=verify_url,
        )

        raw_refresh = generate_opaque_token()
        refresh_exp = datetime.now(timezone.utc) + timedelta(
            days=self.settings.REFRESH_TOKEN_EXPIRE_DAYS
        )
        session_id, _ = await self.repo.create_session_and_refresh_token(
            user_id=user.id,
            token_hash=hash_token(raw_refresh),
            expires_at=refresh_exp,
            user_agent=user_agent,
            ip_address=ip_address,
        )
        access_token, expires_in = create_access_token(user.id, user.role, session_id)
        await self.repo.write_audit_log(
            action="user.signup",
            actor_user_id=user.id,
            resource_type="user",
            resource_id=user.id,
            ip_address=ip_address,
        )

        return (
            AuthTokenResponse(
                access_token=access_token,
                expires_in=expires_in,
                user=user,
                email_verification_sent=mail_res.email_sent,
                delivery_mode=mail_res.delivery_mode,
                dev_verification_token=(
                    raw_verify_token if self.settings.APP_ENV != "production" and not mail_res.email_sent else None
                ),
            ),
            raw_refresh,
            refresh_exp,
        )

    async def signin(
        self,
        req: SignInRequest,
        user_agent: str = "",
        ip_address: str = "",
    ) -> tuple[AuthTokenResponse, str, datetime, bool]:
        user_row = await self.repo.get_user_by_email(req.email)
        if user_row is None or not verify_password(req.password, user_row["password_hash"]):
            await self.repo.write_audit_log(
                action="user.login_failed",
                actor_user_id=user_row["id"] if user_row else None,
                resource_type="auth",
                ip_address=ip_address,
            )
            raise AppError(
                "INVALID_CREDENTIALS",
                "Invalid email address or password.",
                status_code=401,
            )

        if not bool(user_row["is_active"]):
            raise AppError(
                "ACCOUNT_DEACTIVATED",
                "This account has been deactivated. Contact an administrator.",
                status_code=403,
            )

        if self.settings.REQUIRE_EMAIL_VERIFICATION_FOR_LOGIN and not bool(user_row["is_verified"]):
            raise AppError(
                "EMAIL_NOT_VERIFIED",
                "Please verify your email address before signing in.",
                status_code=403,
            )

        raw_refresh = generate_opaque_token()
        ttl_days = (
            self.settings.REMEMBER_ME_DAYS
            if req.remember_me
            else self.settings.REFRESH_TOKEN_EXPIRE_DAYS
        )
        refresh_exp = datetime.now(timezone.utc) + timedelta(days=ttl_days)
        session_id, _ = await self.repo.create_session_and_refresh_token(
            user_id=user_row["id"],
            token_hash=hash_token(raw_refresh),
            expires_at=refresh_exp,
            user_agent=user_agent,
            ip_address=ip_address,
        )
        access_token, expires_in = create_access_token(
            user_row["id"], user_row["role"], session_id
        )
        public_user = await self.repo.get_public_user(user_row["id"])
        assert public_user is not None

        await self.repo.write_audit_log(
            action="user.login_success",
            actor_user_id=user_row["id"],
            resource_type="session",
            resource_id=session_id,
            ip_address=ip_address,
        )
        return (
            AuthTokenResponse(
                access_token=access_token,
                expires_in=expires_in,
                user=public_user,
            ),
            raw_refresh,
            refresh_exp,
            req.remember_me,
        )

    async def refresh(
        self, raw_refresh_token: str | None, ip_address: str = ""
    ) -> tuple[AuthTokenResponse, str, datetime]:
        if not raw_refresh_token:
            raise AppError("REFRESH_TOKEN_MISSING", "Session refresh token missing.", status_code=401)

        rec = await self.repo.get_refresh_token_record(hash_token(raw_refresh_token))
        if rec is None:
            raise AppError("INVALID_REFRESH_TOKEN", "Invalid refresh token.", status_code=401)

        # Reuse detection: if an already rotated/revoked token is replayed, revoke the whole family & session!
        if bool(rec["is_revoked"]) or rec["replaced_by_id"] is not None or bool(rec["session_revoked"]):
            await self.repo.revoke_token_family(rec["family_id"], rec["session_id"])
            await self.repo.write_audit_log(
                action="security.refresh_token_reuse_detected",
                actor_user_id=rec["user_id"],
                resource_type="session",
                resource_id=rec["session_id"],
                ip_address=ip_address,
            )
            raise AppError(
                "REFRESH_TOKEN_REUSED",
                "Session invalidated due to refresh token reuse. Please sign in again.",
                status_code=401,
            )

        if datetime.fromisoformat(rec["expires_at"]) <= datetime.now(timezone.utc):
            await self.repo.revoke_session(rec["session_id"])
            raise AppError("REFRESH_TOKEN_EXPIRED", "Session expired. Please sign in again.", status_code=401)

        user_row = await self.repo.get_user_by_id(rec["user_id"])
        if user_row is None or not bool(user_row["is_active"]):
            await self.repo.revoke_session(rec["session_id"])
            raise AppError("ACCOUNT_INACTIVE", "User account is inactive.", status_code=401)

        new_raw_refresh = generate_opaque_token()
        new_exp = datetime.now(timezone.utc) + timedelta(
            days=self.settings.REFRESH_TOKEN_EXPIRE_DAYS
        )
        await self.repo.rotate_refresh_token(
            old_token_id=rec["id"],
            session_id=rec["session_id"],
            user_id=rec["user_id"],
            family_id=rec["family_id"],
            new_token_hash=hash_token(new_raw_refresh),
            new_expires_at=new_exp,
        )
        access_token, expires_in = create_access_token(
            user_row["id"], user_row["role"], rec["session_id"]
        )
        public_user = await self.repo.get_public_user(user_row["id"])
        assert public_user is not None
        return (
            AuthTokenResponse(
                access_token=access_token,
                expires_in=expires_in,
                user=public_user,
            ),
            new_raw_refresh,
            new_exp,
        )

    async def verify_email(self, raw_token: str) -> GenericMessageResponse:
        consumed = await self.repo.consume_email_verification_token(hash_token(raw_token))
        if consumed is None:
            raise AppError(
                "INVALID_VERIFICATION_TOKEN",
                "Verification link is invalid or has expired.",
                status_code=400,
            )
        await self.repo.write_audit_log(
            action="user.email_verified",
            actor_user_id=consumed["user_id"],
            resource_type="user",
            resource_id=consumed["user_id"],
        )
        return GenericMessageResponse(message="Email verified successfully.")

    async def resend_verification(
        self, email: str, user_id: str | None = None
    ) -> GenericMessageResponse:
        user_row = (
            await self.repo.get_user_by_id(user_id)
            if user_id
            else await self.repo.get_user_by_email(email)
        )
        if user_row is None:
            # Non-enumerating when unauthenticated
            return GenericMessageResponse(
                message="If that account exists and is unverified, verification instructions were generated.",
                email_sent=False,
            )
        if bool(user_row["is_verified"]):
            return GenericMessageResponse(message="Account email is already verified.", email_sent=False)

        raw_token = generate_opaque_token()
        exp = datetime.now(timezone.utc) + timedelta(
            hours=self.settings.EMAIL_VERIFICATION_EXPIRE_HOURS
        )
        await self.repo.create_email_verification_token(
            user_id=user_row["id"],
            token_hash=hash_token(raw_token),
            expires_at=exp,
        )
        verify_url = f"{self.settings.cors_origins[0]}/verify-email?token={raw_token}"
        mail_res = await send_auth_email(
            recipient_email=user_row["email"],
            subject="Verify your VeriLens email address",
            body_text=f"Verify your email by opening:\n{verify_url}\n",
            dev_action_url=verify_url,
        )
        return GenericMessageResponse(
            message=mail_res.message,
            email_sent=mail_res.email_sent,
            delivery_mode=mail_res.delivery_mode,
            dev_verification_token=(
                raw_token if self.settings.APP_ENV != "production" and not mail_res.email_sent else None
            ),
        )

    async def forgot_password(self, email: str, ip_address: str = "") -> GenericMessageResponse:
        # Non-enumerating: identical response regardless of whether email exists
        generic_msg = (
            "If an account with that email address exists, password reset instructions have been processed."
        )
        user_row = await self.repo.get_user_by_email(email)
        if user_row is None or not bool(user_row["is_active"]):
            return GenericMessageResponse(message=generic_msg)

        raw_token = generate_opaque_token()
        exp = datetime.now(timezone.utc) + timedelta(
            minutes=self.settings.PASSWORD_RESET_EXPIRE_MINUTES
        )
        await self.repo.create_password_reset_token(
            user_id=user_row["id"],
            token_hash=hash_token(raw_token),
            expires_at=exp,
        )
        reset_url = f"{self.settings.cors_origins[0]}/reset-password?token={raw_token}"
        mail_res = await send_auth_email(
            recipient_email=user_row["email"],
            subject="Reset your VeriLens password",
            body_text=f"Reset your password within {self.settings.PASSWORD_RESET_EXPIRE_MINUTES} minutes:\n{reset_url}\n",
            dev_action_url=reset_url,
        )
        await self.repo.write_audit_log(
            action="user.password_reset_requested",
            actor_user_id=user_row["id"],
            resource_type="user",
            resource_id=user_row["id"],
            ip_address=ip_address,
        )
        return GenericMessageResponse(
            message=generic_msg,
            email_sent=mail_res.email_sent,
            delivery_mode=mail_res.delivery_mode,
        )

    async def reset_password(
        self, raw_token: str, new_password: str, ip_address: str = ""
    ) -> GenericMessageResponse:
        validate_password_strength(new_password)
        new_hash = hash_password(new_password)
        user_id = await self.repo.consume_password_reset_token(
            hash_token(raw_token), new_hash
        )
        if user_id is None:
            raise AppError(
                "INVALID_RESET_TOKEN",
                "Password reset link is invalid or has expired.",
                status_code=400,
            )
        await self.repo.write_audit_log(
            action="user.password_reset_completed",
            actor_user_id=user_id,
            resource_type="user",
            resource_id=user_id,
            ip_address=ip_address,
        )
        return GenericMessageResponse(
            message="Password reset successfully. All active sessions have been signed out."
        )

    async def logout(self, raw_refresh_token: str | None, user_id: str | None = None) -> None:
        if raw_refresh_token:
            rec = await self.repo.get_refresh_token_record(hash_token(raw_refresh_token))
            if rec:
                await self.repo.revoke_session(rec["session_id"])
                await self.repo.write_audit_log(
                    action="user.logout",
                    actor_user_id=rec["user_id"],
                    resource_type="session",
                    resource_id=rec["session_id"],
                )
                return
        if user_id:
            await self.repo.write_audit_log(action="user.logout", actor_user_id=user_id)

    async def logout_all(self, user_id: str) -> GenericMessageResponse:
        await self.repo.revoke_all_user_sessions(user_id)
        await self.repo.write_audit_log(
            action="user.logout_all_devices",
            actor_user_id=user_id,
            resource_type="user",
            resource_id=user_id,
        )
        return GenericMessageResponse(message="Signed out from all devices.")

    async def list_sessions(self, user_id: str, current_session_id: str) -> list[SessionItemSchema]:
        rows = await self.repo.list_user_sessions(user_id)
        return [
            SessionItemSchema(
                id=r["id"],
                user_agent=r["user_agent"] or "Unknown client",
                ip_address=r["ip_address"] or "unknown",
                is_current=(r["id"] == current_session_id),
                is_revoked=bool(r["is_revoked"]),
                created_at=datetime.fromisoformat(r["created_at"]),
                last_active_at=datetime.fromisoformat(r["last_active_at"]),
                expires_at=datetime.fromisoformat(r["expires_at"]),
            )
            for r in rows
        ]

    async def ensure_bootstrap_admin(self) -> None:
        email = self.settings.ADMIN_BOOTSTRAP_EMAIL.strip()
        password = self.settings.ADMIN_BOOTSTRAP_PASSWORD.strip()
        if not email or not password:
            return
        existing = await self.repo.get_user_by_email(email)
        if existing is not None:
            return
        validate_password_strength(password)
        await self.repo.create_user(
            email=email,
            password_hash=hash_password(password),
            full_name=self.settings.ADMIN_BOOTSTRAP_NAME,
            role="admin",
            is_verified=True,
            terms_accepted=True,
        )
        logger.info("Bootstrapped initial admin account (%s)", email)

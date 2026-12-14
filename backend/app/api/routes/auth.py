"""Authentication REST endpoints (Sign Up, Sign In, Refresh, Logout, Verify Email, Password Reset, Sessions)."""

from datetime import datetime, timezone
from functools import lru_cache

from fastapi import APIRouter, Cookie, Depends, Request, Response

from app.api.deps_auth import AuthenticatedUser, get_current_user
from app.core.config import get_settings
from app.core.security import SlidingWindowRateLimiter
from app.schemas.auth import (
    AuthTokenResponse,
    ForgotPasswordRequest,
    GenericMessageResponse,
    ResendVerificationRequest,
    ResetPasswordRequest,
    SessionItemSchema,
    SignInRequest,
    SignUpRequest,
    UserPublicSchema,
    VerifyEmailRequest,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

REFRESH_COOKIE_NAME = "verilens_refresh_token"


@lru_cache
def get_login_rate_limiter() -> SlidingWindowRateLimiter:
    return SlidingWindowRateLimiter(limit_per_minute=get_settings().LOGIN_RATE_LIMIT_PER_MINUTE)


def _set_refresh_cookie(
    response: Response, raw_token: str, expires_at: datetime, persistent: bool = True
) -> None:
    settings = get_settings()
    max_age = max(60, int((expires_at - datetime.now(timezone.utc)).total_seconds())) if persistent else None
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=raw_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="lax",
        path="/api/v1/auth",
        max_age=max_age,
    )


def _clear_refresh_cookie(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path="/api/v1/auth",
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="lax",
    )


@router.post("/signup", response_model=AuthTokenResponse, status_code=201)
async def signup(request: Request, response: Response, body: SignUpRequest) -> AuthTokenResponse:
    client_ip = request.client.host if request.client else "local"
    get_login_rate_limiter().check(f"signup:{client_ip}")
    user_agent = request.headers.get("User-Agent", "")
    svc = AuthService()
    token_res, raw_refresh, refresh_exp = await svc.signup(
        body, user_agent=user_agent, ip_address=client_ip
    )
    _set_refresh_cookie(response, raw_refresh, refresh_exp, persistent=True)
    return token_res


@router.post("/signin", response_model=AuthTokenResponse)
async def signin(request: Request, response: Response, body: SignInRequest) -> AuthTokenResponse:
    client_ip = request.client.host if request.client else "local"
    limiter = get_login_rate_limiter()
    limiter.check(f"login_ip:{client_ip}")
    limiter.check(f"login:{client_ip}:{body.email.lower()}")

    user_agent = request.headers.get("User-Agent", "")
    svc = AuthService()
    token_res, raw_refresh, refresh_exp, remember_me = await svc.signin(
        body, user_agent=user_agent, ip_address=client_ip
    )
    _set_refresh_cookie(response, raw_refresh, refresh_exp, persistent=remember_me)
    return token_res


@router.post("/refresh", response_model=AuthTokenResponse)
async def refresh_session(
    request: Request,
    response: Response,
    verilens_refresh_token: str | None = Cookie(default=None),
) -> AuthTokenResponse:
    client_ip = request.client.host if request.client else "local"
    svc = AuthService()
    token_res, new_raw_refresh, new_exp = await svc.refresh(
        verilens_refresh_token, ip_address=client_ip
    )
    _set_refresh_cookie(response, new_raw_refresh, new_exp, persistent=True)
    return token_res


@router.post("/logout", response_model=GenericMessageResponse)
async def logout(
    response: Response,
    verilens_refresh_token: str | None = Cookie(default=None),
) -> GenericMessageResponse:
    svc = AuthService()
    await svc.logout(verilens_refresh_token)
    _clear_refresh_cookie(response)
    return GenericMessageResponse(message="Signed out successfully.")


@router.post("/logout-all", response_model=GenericMessageResponse)
async def logout_all_devices(
    response: Response,
    user: AuthenticatedUser = Depends(get_current_user),
) -> GenericMessageResponse:
    svc = AuthService()
    res = await svc.logout_all(user.id)
    _clear_refresh_cookie(response)
    return res


@router.get("/me", response_model=UserPublicSchema)
async def get_me(user: AuthenticatedUser = Depends(get_current_user)) -> UserPublicSchema:
    svc = AuthService()
    profile = await svc.repo.get_public_user(user.id)
    assert profile is not None
    return profile


@router.get("/sessions", response_model=list[SessionItemSchema])
async def list_sessions(user: AuthenticatedUser = Depends(get_current_user)) -> list[SessionItemSchema]:
    svc = AuthService()
    return await svc.list_sessions(user.id, user.session_id)


@router.delete("/sessions/{session_id}", response_model=GenericMessageResponse)
async def revoke_single_session(
    session_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
) -> GenericMessageResponse:
    svc = AuthService()
    await svc.repo.revoke_session(session_id, user_id=user.id)
    return GenericMessageResponse(message="Session revoked.")


@router.post("/verify-email", response_model=GenericMessageResponse)
async def verify_email(body: VerifyEmailRequest) -> GenericMessageResponse:
    svc = AuthService()
    return await svc.verify_email(body.token)


@router.post("/resend-verification", response_model=GenericMessageResponse)
async def resend_verification(
    body: ResendVerificationRequest,
    request: Request,
) -> GenericMessageResponse:
    client_ip = request.client.host if request.client else "local"
    get_login_rate_limiter().check(f"resend:{client_ip}")
    svc = AuthService()
    return await svc.resend_verification(email=str(body.email or ""))


@router.post("/forgot-password", response_model=GenericMessageResponse)
async def forgot_password(
    request: Request, body: ForgotPasswordRequest
) -> GenericMessageResponse:
    client_ip = request.client.host if request.client else "local"
    get_login_rate_limiter().check(f"forgot:{client_ip}")
    svc = AuthService()
    return await svc.forgot_password(str(body.email), ip_address=client_ip)


@router.post("/reset-password", response_model=GenericMessageResponse)
async def reset_password(
    request: Request, body: ResetPasswordRequest
) -> GenericMessageResponse:
    client_ip = request.client.host if request.client else "local"
    svc = AuthService()
    return await svc.reset_password(body.token, body.new_password, ip_address=client_ip)

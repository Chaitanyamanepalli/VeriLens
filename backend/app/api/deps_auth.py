"""FastAPI authentication and role-based authorization dependencies."""

from dataclasses import dataclass

from fastapi import Depends, Header, Query

from app.core.auth_security import decode_access_token
from app.core.errors import AppError
from app.db.auth_repository import AuthRepository


@dataclass
class AuthenticatedUser:
    id: str
    email: str
    full_name: str
    role: str
    is_active: bool
    is_verified: bool
    session_id: str


async def get_current_user(
    authorization: str | None = Header(default=None),
    token: str | None = Query(default=None),
) -> AuthenticatedUser:
    """Validate Bearer JWT (or SSE query token fallback) and active user session."""
    raw_token: str | None = None
    if authorization and authorization.lower().startswith("bearer "):
        raw_token = authorization[7:].strip()
    elif token:
        # EventSource in browsers cannot set custom Authorization headers
        raw_token = token.strip()

    if not raw_token:
        raise AppError("NOT_AUTHENTICATED", "Authentication required.", status_code=401)

    payload = decode_access_token(raw_token)
    user_id = payload["sub"]
    session_id = payload["sid"]

    repo = AuthRepository()
    if not await repo.is_session_active(session_id):
        raise AppError("SESSION_REVOKED", "Session is no longer active. Please sign in again.", status_code=401)

    user_row = await repo.get_user_by_id(user_id)
    if user_row is None:
        raise AppError("USER_NOT_FOUND", "Authenticated user no longer exists.", status_code=401)
    if not bool(user_row["is_active"]):
        raise AppError("ACCOUNT_DEACTIVATED", "Account is deactivated.", status_code=403)

    return AuthenticatedUser(
        id=user_row["id"],
        email=user_row["email"],
        full_name=user_row["full_name"],
        role=user_row["role"],
        is_active=bool(user_row["is_active"]),
        is_verified=bool(user_row["is_verified"]),
        session_id=session_id,
    )


async def require_admin(user: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
    """Enforce administrator role."""
    if user.role != "admin":
        raise AppError("FORBIDDEN", "Administrator privileges required.", status_code=403)
    return user

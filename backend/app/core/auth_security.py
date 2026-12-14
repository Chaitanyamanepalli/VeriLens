"""Authentication security primitives: Argon2id password hashing, JWT access tokens, and opaque token helpers."""

import hashlib
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.core.config import get_settings
from app.core.errors import AppError

_password_hasher = PasswordHasher(time_cost=2, memory_cost=65536, parallelism=2)

PASSWORD_UPPER = re.compile(r"[A-Z]")
PASSWORD_LOWER = re.compile(r"[a-z]")
PASSWORD_DIGIT = re.compile(r"\d")
PASSWORD_SPECIAL = re.compile(r"[^A-Za-z0-9]")


def validate_password_strength(password: str) -> None:
    """Enforce strong password rules."""
    errors: list[str] = []
    if len(password) < 8:
        errors.append("at least 8 characters")
    if not PASSWORD_UPPER.search(password):
        errors.append("one uppercase letter")
    if not PASSWORD_LOWER.search(password):
        errors.append("one lowercase letter")
    if not PASSWORD_DIGIT.search(password):
        errors.append("one digit")
    if not PASSWORD_SPECIAL.search(password):
        errors.append("one special character")
    if errors:
        raise AppError(
            "WEAK_PASSWORD",
            f"Password must contain {', '.join(errors)}.",
            status_code=400,
        )


def hash_password(plain_password: str) -> str:
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return _password_hasher.verify(password_hash, plain_password)
    except VerifyMismatchError:
        return False
    except Exception:
        return False


def generate_opaque_token() -> str:
    """Generate a cryptographically random URL-safe token."""
    return secrets.token_urlsafe(48)


def hash_token(raw_token: str) -> str:
    """Hash opaque tokens with SHA-256 before storing in the database."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_access_token(
    user_id: str,
    role: str,
    session_id: str,
    expires_minutes: int | None = None,
) -> tuple[str, int]:
    settings = get_settings()
    ttl_minutes = expires_minutes or settings.ACCESS_TOKEN_EXPIRE_MINUTES
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=ttl_minutes)
    payload: dict[str, Any] = {
        "sub": user_id,
        "role": role,
        "sid": session_id,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, settings.effective_jwt_secret, algorithm=settings.JWT_ALGORITHM)
    return token, ttl_minutes * 60


def decode_access_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.effective_jwt_secret,
            algorithms=[settings.JWT_ALGORITHM],
        )
    except jwt.ExpiredSignatureError as exc:
        raise AppError("TOKEN_EXPIRED", "Access token has expired.", status_code=401) from exc
    except jwt.InvalidTokenError as exc:
        raise AppError("INVALID_TOKEN", "Invalid authentication token.", status_code=401) from exc

    if payload.get("type") != "access" or not payload.get("sub") or not payload.get("sid"):
        raise AppError("INVALID_TOKEN", "Malformed authentication token.", status_code=401)
    return payload

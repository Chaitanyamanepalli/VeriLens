"""Tests for Phase 1 Authentication: signup, signin, verification, reset, refresh rotation, reuse detection."""

from datetime import datetime, timedelta, timezone

from app.core.auth_security import create_access_token, hash_token
from app.db.auth_repository import AuthRepository


def test_signup_duplicate_and_email_verification(client):
    # Unauthenticated /me returns 401
    assert client.get("/api/v1/auth/me").status_code == 401

    # Weak password rejected
    weak = client.post(
        "/api/v1/auth/signup",
        json={
            "full_name": "Alice Tester",
            "email": "alice@example.com",
            "password": "password",
            "confirm_password": "password",
            "accept_terms": True,
        },
    )
    assert weak.status_code == 400
    assert weak.json()["error"]["code"] == "WEAK_PASSWORD"

    # Valid signup
    ok = client.post(
        "/api/v1/auth/signup",
        json={
            "full_name": "Alice Tester",
            "email": "Alice@example.com",
            "password": "StrongPassword!123",
            "confirm_password": "StrongPassword!123",
            "accept_terms": True,
        },
    )
    assert ok.status_code == 201
    body = ok.json()
    assert body["access_token"]
    assert body["user"]["email"] == "alice@example.com"
    assert body["user"]["is_verified"] is False
    dev_token = body["dev_verification_token"]
    assert dev_token

    # Duplicate email rejected (case-insensitive)
    dup = client.post(
        "/api/v1/auth/signup",
        json={
            "full_name": "Alice Two",
            "email": "alice@example.com",
            "password": "StrongPassword!123",
            "confirm_password": "StrongPassword!123",
            "accept_terms": True,
        },
    )
    assert dup.status_code == 409

    # Verify email consumes token and sets is_verified=True
    ver = client.post("/api/v1/auth/verify-email", json={"token": dev_token})
    assert ver.status_code == 200
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200
    assert me.json()["is_verified"] is True


def test_signin_refresh_rotation_reuse_detection_and_logout(client):
    client.post(
        "/api/v1/auth/signup",
        json={
            "full_name": "Bob Reviewer",
            "email": "bob@example.com",
            "password": "StrongPassword!123",
            "confirm_password": "StrongPassword!123",
            "accept_terms": True,
        },
    )

    # Wrong password rejected
    bad = client.post(
        "/api/v1/auth/signin",
        json={"email": "bob@example.com", "password": "WrongPassword!1", "remember_me": False},
    )
    assert bad.status_code == 401

    # Valid login sets refresh cookie
    login = client.post(
        "/api/v1/auth/signin",
        json={"email": "bob@example.com", "password": "StrongPassword!123", "remember_me": True},
    )
    assert login.status_code == 200
    old_cookie = client.cookies.get("verilens_refresh_token")
    assert old_cookie

    # Refresh rotates token and sets a new cookie
    ref1 = client.post("/api/v1/auth/refresh")
    assert ref1.status_code == 200
    new_cookie = client.cookies.get("verilens_refresh_token")
    assert new_cookie and new_cookie != old_cookie

    # Replaying old rotated refresh token triggers reuse detection & revokes session
    client.cookies.set("verilens_refresh_token", old_cookie)
    replay = client.post("/api/v1/auth/refresh")
    assert replay.status_code == 401
    assert replay.json()["error"]["code"] == "REFRESH_TOKEN_REUSED"

    # Even the previously valid rotated token is now revoked because its family was invalidated
    client.cookies.set("verilens_refresh_token", new_cookie)
    after_reuse = client.post("/api/v1/auth/refresh")
    assert after_reuse.status_code == 401


def test_forgot_reset_password_and_logout_all(client):
    signup = client.post(
        "/api/v1/auth/signup",
        json={
            "full_name": "Carol Reset",
            "email": "carol@example.com",
            "password": "StrongPassword!123",
            "confirm_password": "StrongPassword!123",
            "accept_terms": True,
        },
    )
    access_token = signup.json()["access_token"]
    user_id = signup.json()["user"]["id"]

    # Non-enumerating forgot-password returns 200 for unknown email too
    unknown_fp = client.post("/api/v1/auth/forgot-password", json={"email": "nobody@example.com"})
    assert unknown_fp.status_code == 200

    # Inject a known reset token in DB to test reset flow end-to-end without reading logs
    import asyncio
    raw_reset = "test-reset-token-1234567890"
    exp = datetime.now(timezone.utc) + timedelta(minutes=15)
    asyncio.run(AuthRepository().create_password_reset_token(user_id, hash_token(raw_reset), exp))

    reset = client.post(
        "/api/v1/auth/reset-password",
        json={
            "token": raw_reset,
            "new_password": "NewStrongPassword!456",
            "confirm_password": "NewStrongPassword!456",
        },
    )
    assert reset.status_code == 200

    # Old access token session was revoked by reset
    me_old = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access_token}"})
    assert me_old.status_code == 401

    # Can sign in with new password and logout-all
    relogin = client.post(
        "/api/v1/auth/signin",
        json={"email": "carol@example.com", "password": "NewStrongPassword!456", "remember_me": False},
    )
    assert relogin.status_code == 200
    new_access = relogin.json()["access_token"]

    la = client.post("/api/v1/auth/logout-all", headers={"Authorization": f"Bearer {new_access}"})
    assert la.status_code == 200
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {new_access}"}).status_code == 401

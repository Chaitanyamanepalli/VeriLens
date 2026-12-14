"""Shared pytest fixtures for zero-cost offline backend testing."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_rate_limiter
from app.api.routes.auth import get_login_rate_limiter
from app.cache.memory_cache import get_cache
from app.core.config import get_settings
from app.main import create_app


@pytest.fixture()
def temp_env(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "test_verilens.db"
    upload_dir = tmp_path / "uploads"
    avatar_dir = tmp_path / "avatars"
    upload_dir.mkdir(parents=True, exist_ok=True)
    avatar_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    monkeypatch.setenv("SEARCH_PROVIDER", "fixture")
    monkeypatch.setenv("SQLITE_PATH", str(db_file))
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{db_file}")
    monkeypatch.setenv("UPLOAD_DIR", str(upload_dir))
    monkeypatch.setenv("AVATAR_DIR", str(avatar_dir))
    monkeypatch.setenv("GROQ_API_KEY", "")
    monkeypatch.setenv("TAVILY_API_KEY", "")
    monkeypatch.setenv("JWT_SECRET_KEY", "verilens-test-secret-key-minimum-32-chars")
    monkeypatch.setenv("ADMIN_BOOTSTRAP_EMAIL", "admin@example.com")
    monkeypatch.setenv("ADMIN_BOOTSTRAP_PASSWORD", "AdminPass123!")

    get_settings.cache_clear()
    get_cache().clear()
    get_rate_limiter()._hits.clear()
    get_login_rate_limiter()._hits.clear()
    yield tmp_path
    get_settings.cache_clear()


def register_user(
    tc: TestClient,
    email: str = "alice@example.com",
    password: str = "StrongPass123!",
    full_name: str = "Alice Tester",
) -> dict:
    res = tc.post(
        "/api/v1/auth/signup",
        json={
            "full_name": full_name,
            "email": email,
            "password": password,
            "confirm_password": password,
            "accept_terms": True,
        },
    )
    assert res.status_code in (200, 201), res.text
    return res.json()


@pytest.fixture()
def client(temp_env):
    app = create_app()
    with TestClient(app) as tc:
        yield tc


@pytest.fixture()
def auth_client(temp_env):
    """TestClient authenticated as a default test user via Authorization header."""
    app = create_app()
    with TestClient(app) as tc:
        auth_data = register_user(tc, email="tester@example.com")
        tc.headers.update({"Authorization": f"Bearer {auth_data['access_token']}"})
        yield tc

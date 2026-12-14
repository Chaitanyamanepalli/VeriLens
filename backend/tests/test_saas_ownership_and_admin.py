"""Tests for multi-user isolation, SaaS history/profile/settings/dashboard/usage, and admin RBAC."""

import json
import sqlite3
from datetime import datetime, timezone

from app.core.config import get_settings
from tests.conftest import register_user
from tests.test_retrieval_and_pdf import _create_sample_pdf_bytes


def test_multi_user_isolation_and_legacy_row_protection(client, monkeypatch):
    # Register User A and User B cleanly on the same client without persistent headers
    user_a = register_user(client, email="usera@example.com", full_name="User A")
    headers_a = {"Authorization": f"Bearer {user_a['access_token']}"}
    # Clear cookies before registering User B so sessions stay clean
    client.cookies.clear()
    user_b = register_user(client, email="userb@example.com", full_name="User B")
    headers_b = {"Authorization": f"Bearer {user_b['access_token']}"}
    client.cookies.clear()

    # Seed a legacy unowned analysis (owner_id = NULL) directly in SQLite
    db_path = get_settings().SQLITE_PATH
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO analyses (
                id, owner_id, prompt, mode, draft_text, provider, model, verifier_provider,
                verifier_model, prompt_version, evidence_origin, overall_trust_score,
                verified_count, uncertain_count, hallucinated_count,
                verification_error_count, total_duration_ms, created_at
            ) VALUES (?, NULL, 'Legacy historical prompt', 'web', 'Draft', 'mock', 'mock-test-v1',
                      'mock', 'mock-test-v1', 'v1', 'fixture', 90.0, 1, 0, 0, 0, 100, ?)
            """,
            ("legacy-001", datetime.now(timezone.utc).isoformat()),
        )
        conn.commit()

    # User A creates an analysis and uploads a PDF
    pdf_bytes = _create_sample_pdf_bytes(["Chandrayaan-3 landed near the lunar south pole in 2023."])
    up_a = client.post(
        "/api/v1/documents",
        files={"file": ("secret_a.pdf", pdf_bytes, "application/pdf")},
        headers=headers_a,
    )
    assert up_a.status_code == 200
    doc_a = up_a.json()["document_id"]

    ana_a = client.post(
        "/api/v1/analyze",
        json={
            "prompt": "Did Chandrayaan-3 land on the Moon?",
            "mode": "web",
            "options": {"use_demo_fixture": True},
        },
        headers=headers_a,
    )
    assert ana_a.status_code == 200
    aid_a = ana_a.json()["analysis_id"]
    cid_a = ana_a.json()["sentences"][0]["id"]

    # User B cannot see legacy row or User A's analysis in history, dashboard, or analytics
    hist_b = client.get("/api/v1/analyses", headers=headers_b)
    assert hist_b.status_code == 200
    assert hist_b.json() == []

    # User B receives 403 on User A's and legacy's analyses and User A's PDF
    assert client.get(f"/api/v1/analyses/{aid_a}", headers=headers_b).status_code == 403
    assert client.get("/api/v1/analyses/legacy-001", headers=headers_b).status_code == 403
    assert client.patch(
        f"/api/v1/analyses/{aid_a}/rename", json={"title": "Hijacked"}, headers=headers_b
    ).status_code == 403
    assert client.post(
        f"/api/v1/analyses/{aid_a}/claims/{cid_a}/heal",
        json={"corrected_text": "Hijack"},
        headers=headers_b,
    ).status_code == 403
    assert client.delete(f"/api/v1/analyses/{aid_a}", headers=headers_b).status_code == 403
    assert client.get(f"/api/v1/documents/{doc_a}", headers=headers_b).status_code == 403
    assert client.get(f"/api/v1/documents/{doc_a}/file", headers=headers_b).status_code == 403
    assert client.delete(f"/api/v1/documents/{doc_a}", headers=headers_b).status_code == 403
    assert client.post(
        "/api/v1/analyze",
        json={"prompt": "Read A's PDF", "mode": "pdf", "document_id": doc_a},
        headers=headers_b,
    ).status_code == 403

    # Bulk delete scoped to User B cannot delete User A's analysis
    bulk_b = client.post(
        "/api/v1/analyses/bulk-delete", json={"analysis_ids": [aid_a]}, headers=headers_b
    )
    assert bulk_b.status_code == 200
    assert bulk_b.json()["deleted_count"] == 0
    assert client.get(f"/api/v1/analyses/{aid_a}", headers=headers_a).status_code == 200


def test_dashboard_history_profile_settings_notifications_and_usage_limits(client, monkeypatch):
    user = register_user(client, email="saasuser@example.com", password="Password123!")
    headers = {"Authorization": f"Bearer {user['access_token']}"}
    client.cookies.clear()

    # Run two analyses
    r1 = client.post(
        "/api/v1/analyze",
        json={"prompt": "Did Chandrayaan-3 land safely?", "mode": "web", "options": {"use_demo_fixture": True}},
        headers=headers,
    )
    assert r1.status_code == 200
    aid1 = r1.json()["analysis_id"]

    r2 = client.post(
        "/api/v1/analyze",
        json={"prompt": "Second verification prompt.", "mode": "web", "options": {"use_demo_fixture": True}},
        headers=headers,
    )
    assert r2.status_code == 200
    aid2 = r2.json()["analysis_id"]

    # Enhanced History: rename, favorite, search, filter, bulk delete
    assert client.patch(
        f"/api/v1/analyses/{aid1}/rename", json={"title": "Lunar Mission"}, headers=headers
    ).status_code == 200
    assert client.patch(
        f"/api/v1/analyses/{aid1}/favorite", json={"is_favorite": True}, headers=headers
    ).status_code == 200

    favs = client.get("/api/v1/analyses?favorites_only=true&search=Lunar", headers=headers)
    assert favs.status_code == 200
    assert len(favs.json()) == 1
    assert favs.json()[0]["title"] == "Lunar Mission"

    # Dashboard metrics computed strictly from real DB records
    dash = client.get("/api/v1/dashboard", headers=headers)
    assert dash.status_code == 200
    d = dash.json()
    assert d["total_verifications"] == 2
    assert d["total_claims_checked"] >= 2
    assert len(d["recent_activity"]) == 2

    # Notifications created for verification completions
    notifs = client.get("/api/v1/notifications", headers=headers)
    assert notifs.status_code == 200
    assert notifs.json()["unread_count"] >= 2
    assert client.post("/api/v1/notifications/read-all", headers=headers).status_code == 200
    assert client.get("/api/v1/notifications", headers=headers).json()["unread_count"] == 0

    # Settings save & retrieval
    saved_settings = client.put(
        "/api/v1/user-settings",
        json={
            "default_provider": "mock",
            "default_generator_model": "mock-test-v1",
            "default_verifier_model": "mock-test-v1",
            "default_mode": "web",
            "display_density": "compact",
            "notify_verification_done": True,
            "notify_security_alerts": True,
            "notify_usage_alerts": True,
            "email_notifications": False,
            "retention_days": 90,
        },
        headers=headers,
    )
    assert saved_settings.status_code == 200
    assert saved_settings.json()["display_density"] == "compact"

    # Profile update + avatar upload + change password + export
    prof = client.patch(
        "/api/v1/profile",
        json={"full_name": "Updated Name", "organization": "VeriLens QA", "bio": "Researcher"},
        headers=headers,
    )
    assert prof.status_code == 200
    assert prof.json()["full_name"] == "Updated Name"

    png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    av = client.post(
        "/api/v1/profile/avatar",
        files={"file": ("avatar.png", png_bytes, "image/png")},
        headers=headers,
    )
    assert av.status_code == 200
    avatar_url = av.json()["avatar_url"]
    assert avatar_url
    assert client.get(avatar_url).status_code == 200

    pw = client.post(
        "/api/v1/profile/change-password",
        json={
            "current_password": "Password123!",
            "new_password": "NewStrongPassword99!",
            "confirm_password": "NewStrongPassword99!",
        },
        headers=headers,
    )
    assert pw.status_code == 200

    export = client.get("/api/v1/profile/export", headers=headers)
    assert export.status_code == 200
    assert len(export.json()["analyses"]) == 2

    # Usage limit enforcement when ENFORCE_USAGE_LIMITS=true
    monkeypatch.setenv("ENFORCE_USAGE_LIMITS", "true")
    monkeypatch.setenv("FREE_DAILY_ANALYSES_LIMIT", "2")
    get_settings.cache_clear()
    usage = client.get("/api/v1/usage", headers=headers)
    assert usage.status_code == 200
    assert usage.json()["daily_analyses"] == 2
    blocked = client.post(
        "/api/v1/analyze",
        json={"prompt": "Should exceed daily limit.", "mode": "web", "options": {"use_demo_fixture": True}},
        headers=headers,
    )
    assert blocked.status_code == 429

    # Bulk delete remaining analyses & account self-deletion
    assert client.post(
        "/api/v1/analyses/bulk-delete", json={"analysis_ids": [aid1, aid2]}, headers=headers
    ).json()["deleted_count"] == 2
    deleted = client.post(
        "/api/v1/profile/delete",
        json={"password": "NewStrongPassword99!", "confirm_text": "DELETE"},
        headers=headers,
    )
    assert deleted.status_code == 200


def test_admin_rbac_user_management_and_monitoring(client):
    normal = register_user(client, email="normal@example.com", password="NormalPass123!")
    normal_headers = {"Authorization": f"Bearer {normal['access_token']}"}
    client.cookies.clear()

    # Non-admin users are denied access to admin endpoints
    assert client.get("/api/v1/admin/overview", headers=normal_headers).status_code == 403
    assert client.get("/api/v1/admin/users", headers=normal_headers).status_code == 403
    assert client.get("/api/v1/admin/monitoring", headers=normal_headers).status_code == 403

    # Sign in as bootstrapped admin
    admin_login = client.post(
        "/api/v1/auth/signin",
        json={"email": "admin@example.com", "password": "AdminPass123!", "remember_me": False},
    )
    assert admin_login.status_code == 200
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

    ov = client.get("/api/v1/admin/overview", headers=admin_headers)
    assert ov.status_code == 200
    assert ov.json()["total_users"] >= 2

    users = client.get("/api/v1/admin/users?search=normal", headers=admin_headers)
    assert users.status_code == 200
    assert len(users.json()) == 1
    target_id = users.json()[0]["id"]

    # Deactivate user & verify user is blocked
    patch_res = client.patch(
        f"/api/v1/admin/users/{target_id}",
        json={"is_active": False},
        headers=admin_headers,
    )
    assert patch_res.status_code == 200
    assert client.get("/api/v1/analyses", headers=normal_headers).status_code in (401, 403)

    mon = client.get("/api/v1/admin/monitoring", headers=admin_headers)
    assert mon.status_code == 200
    mon_dump = json.dumps(mon.json())
    assert "password_hash" not in mon_dump
    assert "GROQ_API_KEY" not in mon_dump

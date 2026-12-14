"""Tests for health endpoints, Pydantic request validation, and trust score math."""

from app.db.repositories import compute_trust_score
from app.schemas.claim import ClaimSchema
from app.schemas.common import ClaimStatus, EvidenceRelationship


def test_health_and_ready(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"

    ready = client.get("/api/v1/health/ready")
    assert ready.status_code == 200
    body = ready.json()
    assert body["database"] == "ok"
    assert body["groq_configured"] is False
    assert body["tavily_configured"] is False


def test_analyze_validation_errors(client, auth_client):
    # Unauthenticated request is rejected
    unauth = client.post("/api/v1/analyze", json={"prompt": "Explain Mars.", "mode": "web"})
    assert unauth.status_code == 401

    # Prompt too short
    r1 = auth_client.post("/api/v1/analyze", json={"prompt": "hi", "mode": "web"})
    assert r1.status_code == 422
    assert r1.json()["error"]["code"] == "VALIDATION_ERROR"

    # PDF mode without document_id
    r2 = auth_client.post("/api/v1/analyze", json={"prompt": "Explain the PDF content.", "mode": "pdf"})
    assert r2.status_code == 422


def test_trust_score_does_not_reward_confident_hallucinations():
    claims = [
        ClaimSchema(
            id="c1",
            order=1,
            original_text="Fact A",
            resolved_claim="Fact A",
            current_text="Fact A",
            status=ClaimStatus.HALLUCINATED,
            confidence=95,
            evidence_relationship=EvidenceRelationship.CONTRADICTS,
            verdict_rationale="Directly contradicted.",
            defender_summary="None",
            skeptic_summary="Contradicted",
        )
    ]
    score, v, u, h, err = compute_trust_score(claims)
    assert (v, u, h, err) == (0, 0, 1, 0)
    assert score < 5.0  # 95% confidence in hallucination must NOT look like 95% trust

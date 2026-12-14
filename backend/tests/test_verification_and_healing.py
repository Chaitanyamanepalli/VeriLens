"""End-to-end integration tests for web/PDF analysis, healing, reverification, benchmarks, and security."""

import json
import time
from tests.test_retrieval_and_pdf import _create_sample_pdf_bytes


def test_end_to_end_web_analysis_heal_and_reverify(auth_client):
    res = auth_client.post(
        "/api/v1/analyze",
        json={
            "prompt": "Did Chandrayaan-3 successfully land on the Moon?",
            "mode": "web",
            "options": {"use_demo_fixture": True},
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["analysis_id"]
    assert data["evidence_origin"] == "fixture"
    assert len(data["sentences"]) >= 1
    assert len(data["agent_events"]) >= 4

    aid = data["analysis_id"]
    # History & fetch
    hist = auth_client.get("/api/v1/analyses")
    assert hist.status_code == 200
    assert any(item["analysis_id"] == aid for item in hist.json())

    # Heal sentence with custom grounded text
    cid = data["sentences"][0]["id"]
    heal = auth_client.post(
        f"/api/v1/analyses/{aid}/claims/{cid}/heal",
        json={"corrected_text": "Chandrayaan-3 landed near the lunar south pole on August 23, 2023."},
    )
    assert heal.status_code == 200
    assert heal.json()["claim"]["is_healed"] is True
    assert heal.json()["claim"]["healed_reverified"] is False
    assert heal.json()["claim"]["original_text"] == data["sentences"][0]["original_text"]

    # Reverify just that single claim
    reverify = auth_client.post(
        f"/api/v1/analyses/{aid}/claims/{cid}/reverify",
        json={},
    )
    assert reverify.status_code == 200
    assert reverify.json()["claim"]["healed_reverified"] is True


def test_background_start_and_status_polling(auth_client):
    start_res = auth_client.post(
        "/api/v1/analyze/start",
        json={
            "prompt": "Did Chandrayaan-3 successfully land on the Moon?",
            "mode": "web",
            "options": {"use_demo_fixture": True},
        },
    )
    assert start_res.status_code == 202
    aid = start_res.json()["analysis_id"]

    final_status = None
    for _ in range(30):
        st = auth_client.get(f"/api/v1/analyses/{aid}/status")
        assert st.status_code == 200
        final_status = st.json()["status"]
        if final_status == "completed":
            break
        time.sleep(0.05)

    assert final_status == "completed"
    fetched = auth_client.get(f"/api/v1/analyses/{aid}")
    assert fetched.status_code == 200
    assert fetched.json()["analysis_id"] == aid


def test_pdf_mode_isolates_to_uploaded_pdf(auth_client):
    pdf_bytes = _create_sample_pdf_bytes([
        "Chandrayaan-3 landed on August 23, 2023 near the lunar south pole.",
        "India became the fourth country to achieve a soft landing on the Moon.",
    ])
    up = auth_client.post(
        "/api/v1/documents",
        files={"file": ("chandrayaan_notes.pdf", pdf_bytes, "application/pdf")},
    )
    doc_id = up.json()["document_id"]

    res = auth_client.post(
        "/api/v1/analyze",
        json={"prompt": "Summarize Chandrayaan-3 landing.", "mode": "pdf", "document_id": doc_id},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["evidence_origin"] == "pdf"
    for claim in body["sentences"]:
        for src in claim["sources"]:
            assert src["document_id"] == doc_id
            assert src["url"] is None
            assert src["page_number"] is not None


def test_benchmark_evaluation_and_analytics(auth_client):
    run_res = auth_client.post(
        "/api/v1/evaluations/runs",
        json={"dataset_name": "verilens_benchmark_v1", "provider": "mock", "limit": 6},
    )
    assert run_res.status_code == 200
    run = run_res.json()
    assert run["metrics"]["total_cases"] == 6
    assert run["metrics"]["unsupported_to_hallucinated_errors"] == 0
    assert "confusion_matrix" in run["metrics"]

    # Analytics summary
    analytics = auth_client.get("/api/v1/analytics/summary")
    assert analytics.status_code == 200
    assert "cache_stats" in analytics.json()

    # Providers catalog never leaks secret keys
    providers = auth_client.get("/api/v1/settings/providers")
    assert providers.status_code == 200
    raw_dump = json.dumps(providers.json())
    assert "GROQ_API_KEY" not in raw_dump
    assert "TAVILY_API_KEY" not in raw_dump

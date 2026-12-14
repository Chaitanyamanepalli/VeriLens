"""Tests for PDF upload validation, page-aware chunking, caching, and search unavailability."""

import io
import pytest
from pypdf import PdfWriter

from app.cache.memory_cache import TTLCache
from app.services.retrieval.tavily_search import TavilySearchService
from app.schemas.common import EvidenceOrigin


def _create_sample_pdf_bytes(texts: list[str]) -> bytes:
    """Create a valid PDF in-memory using a minimal content stream per page."""
    # Build raw minimal PDF with readable text operators so pypdf extracts exact page text
    objects: list[bytes] = []
    # 1: Catalog, 2: Pages
    page_ids = []
    font_id = 3 + len(texts) * 2

    for idx, txt in enumerate(texts):
        page_obj_id = 3 + idx * 2
        content_obj_id = 4 + idx * 2
        page_ids.append(page_obj_id)
        safe_txt = txt.replace("(", "\\(").replace(")", "\\)")
        stream = f"BT /F1 12 Tf 72 720 Td ({safe_txt}) Tj ET".encode("latin-1")
        objects.append(
            f"{page_obj_id} 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 {font_id} 0 R >> >> /Contents {content_obj_id} 0 R >> endobj\n".encode("latin-1")
        )
        objects.append(
            f"{content_obj_id} 0 obj << /Length {len(stream)} >> stream\n".encode("latin-1")
            + stream
            + b"\nendstream endobj\n"
        )

    kids = " ".join(f"{pid} 0 R" for pid in page_ids)
    header = b"%PDF-1.4\n"
    cat = b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
    pages = f"2 0 obj << /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >> endobj\n".encode("latin-1")
    font = f"{font_id} 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n".encode("latin-1")

    all_objs = [cat, pages, *objects, font]
    buf = io.BytesIO()
    buf.write(header)
    offsets = [0]
    for obj in all_objs:
        offsets.append(buf.tell())
        buf.write(obj)
    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offsets[1:]:
        buf.write(f"{off:010d} 00000 n \n".encode("latin-1"))
    buf.write(f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF".encode("latin-1"))
    return buf.getvalue()


def test_pdf_upload_validation_and_page_chunks(auth_client):
    # Invalid extension
    bad = auth_client.post(
        "/api/v1/documents",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert bad.status_code == 400
    assert bad.json()["error"]["code"] == "INVALID_FILE_TYPE"

    # Valid multi-page PDF
    pdf_bytes = _create_sample_pdf_bytes([
        "Page one states the Chandrayaan mission launched in July 2023.",
        "Page two describes the lunar south pole landing on August 23, 2023.",
    ])
    up = auth_client.post(
        "/api/v1/documents",
        files={"file": ("../evil_path/lecture.pdf", pdf_bytes, "application/pdf")},
    )
    assert up.status_code == 200
    data = up.json()
    assert data["page_count"] == 2
    assert data["chunk_count"] >= 2
    assert ".." not in data["filename"]

    doc_id = data["document_id"]
    detail = auth_client.get(f"/api/v1/documents/{doc_id}")
    assert detail.status_code == 200
    assert detail.json()["chunks"][0]["page_number"] == 1
    assert detail.json()["chunks"][1]["page_number"] == 2

    deleted = auth_client.delete(f"/api/v1/documents/{doc_id}")
    assert deleted.status_code == 200
    assert auth_client.get(f"/api/v1/documents/{doc_id}").status_code == 404


@pytest.mark.asyncio
async def test_tavily_reports_unavailable_without_fabricating_sources(temp_env, monkeypatch):
    monkeypatch.setenv("SEARCH_PROVIDER", "tavily")
    monkeypatch.setenv("TAVILY_API_KEY", "")
    from app.core.config import get_settings

    get_settings.cache_clear()
    svc = TavilySearchService(cache=TTLCache(default_ttl_seconds=60))
    outcome = await svc.search("Chandrayaan-3 landing date")
    assert outcome.origin == EvidenceOrigin.UNAVAILABLE
    assert outcome.results == []
    assert "unavailable" in (outcome.warning or "").lower()

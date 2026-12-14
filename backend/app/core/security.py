"""Security utilities: upload validation, path safety, rate limiting, and prompt-injection isolation."""

import hashlib
import re
import time
from collections import defaultdict, deque
from pathlib import Path
from urllib.parse import urlparse

from app.core.errors import AppError

PDF_MAGIC_BYTES = b"%PDF-"
ALLOWED_URL_SCHEMES = {"http", "https"}
INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"system\s*:\s*you\s+are", re.IGNORECASE),
    re.compile(r"override\s+verdict", re.IGNORECASE),
]


def sanitize_filename(filename: str) -> str:
    """Strip directory traversal and unsafe characters from uploaded filenames."""
    base = Path(filename or "document.pdf").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    return cleaned[:120] or "document.pdf"


def validate_pdf_upload(
    filename: str,
    content_type: str | None,
    payload: bytes,
    max_bytes: int,
) -> str:
    """Validate uploaded PDF extension, MIME, magic header, and size."""
    safe_name = sanitize_filename(filename)
    if not safe_name.lower().endswith(".pdf"):
        raise AppError("INVALID_FILE_TYPE", "Only PDF files are supported.", status_code=400)

    if content_type and content_type.lower() not in {
        "application/pdf",
        "application/x-pdf",
        "application/octet-stream",
    }:
        raise AppError("INVALID_MIME_TYPE", f"Unsupported MIME type: {content_type}", status_code=400)

    if len(payload) == 0:
        raise AppError("EMPTY_PDF_FILE", "Uploaded PDF file is empty.", status_code=400)

    if len(payload) > max_bytes:
        raise AppError(
            "FILE_TOO_LARGE",
            f"PDF exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB.",
            status_code=413,
        )

    if not payload.lstrip().startswith(PDF_MAGIC_BYTES):
        raise AppError("INVALID_PDF_SIGNATURE", "File does not have a valid PDF signature.", status_code=400)

    return safe_name


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def is_safe_http_url(url: str | None) -> bool:
    """Reject javascript:, data:, file:, or malformed URLs."""
    if not url:
        return False
    try:
        parsed = urlparse(url.strip())
        return parsed.scheme.lower() in ALLOWED_URL_SCHEMES and bool(parsed.netloc)
    except Exception:
        return False


def sanitize_untrusted_evidence_text(text: str, max_chars: int = 1200) -> str:
    """Neutralize prompt-injection directives inside retrieved web/PDF text."""
    cleaned = (text or "").replace("\x00", " ").strip()
    for pattern in INJECTION_PATTERNS:
        cleaned = pattern.sub("[redacted-instruction-like-text]", cleaned)
    return cleaned[:max_chars]


class SlidingWindowRateLimiter:
    """Simple per-client sliding-window rate limiter."""

    def __init__(self, limit_per_minute: int = 30) -> None:
        self.limit = limit_per_minute
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, client_key: str) -> None:
        now = time.monotonic()
        window = self._hits[client_key]
        while window and now - window[0] > 60.0:
            window.popleft()
        if len(window) >= self.limit:
            raise AppError(
                "RATE_LIMIT_EXCEEDED",
                "Too many requests. Please wait a moment and try again.",
                status_code=429,
            )
        window.append(now)

"""PDF Processing Service: safe validation, page-aware text extraction, and chunking."""

import io
from pathlib import Path
from uuid import uuid4

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import compute_sha256, validate_pdf_upload
from app.db.repositories import DocumentRepository
from app.schemas.document import DocumentChunkSchema, DocumentUploadResponse


class PDFProcessingService:
    """Extracts page-numbered text from PDFs and creates traceable chunks."""

    def __init__(
        self,
        repository: DocumentRepository | None = None,
        chunk_size: int = 750,
        chunk_overlap: int = 120,
    ) -> None:
        self.settings = get_settings()
        self.repository = repository or DocumentRepository()
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    async def process_upload(
        self,
        filename: str,
        content_type: str | None,
        payload: bytes,
        owner_id: str | None = None,
    ) -> DocumentUploadResponse:
        safe_name = validate_pdf_upload(
            filename=filename,
            content_type=content_type,
            payload=payload,
            max_bytes=self.settings.max_pdf_size_bytes,
        )

        try:
            reader = PdfReader(io.BytesIO(payload))
        except PdfReadError as exc:
            raise AppError(
                "PDF_MALFORMED",
                f"Unable to parse PDF file: {exc}",
                status_code=400,
            ) from exc
        except Exception as exc:
            raise AppError(
                "PDF_MALFORMED",
                "Uploaded file could not be parsed as a valid PDF.",
                status_code=400,
            ) from exc

        if reader.is_encrypted:
            raise AppError(
                "PDF_ENCRYPTED",
                "Encrypted or password-protected PDFs are not supported.",
                status_code=400,
            )

        page_count = len(reader.pages)
        if page_count == 0:
            raise AppError("EMPTY_PDF_FILE", "The uploaded PDF contains zero pages.", status_code=400)
        if page_count > self.settings.MAX_PDF_PAGES:
            raise AppError(
                "PDF_TOO_MANY_PAGES",
                f"PDF has {page_count} pages; maximum allowed is {self.settings.MAX_PDF_PAGES}.",
                status_code=413,
            )

        doc_id = str(uuid4())
        chunks: list[DocumentChunkSchema] = []
        warnings: list[str] = []
        empty_pages = 0

        for idx, page in enumerate(reader.pages):
            page_num = idx + 1
            try:
                raw_text = page.extract_text() or ""
            except Exception:
                raw_text = ""

            cleaned = " ".join(raw_text.split()).strip()
            if not cleaned:
                empty_pages += 1
                continue

            page_chunks = self._chunk_page_text(doc_id, page_num, cleaned)
            chunks.extend(page_chunks)

        if not chunks:
            raise AppError(
                "PDF_TEXT_EXTRACTION_FAILED",
                "No readable text could be extracted from this PDF. Scanned image-only PDFs require OCR, which is not enabled.",
                status_code=400,
            )

        if empty_pages > 0:
            warnings.append(
                f"{empty_pages} of {page_count} pages contained no extractable text (possibly scanned images)."
            )

        upload_dir = Path(self.settings.UPLOAD_DIR)
        upload_dir.mkdir(parents=True, exist_ok=True)
        # Server-side UUID filename prevents any path traversal
        dest_path = upload_dir / f"{doc_id}.pdf"
        dest_path.write_bytes(payload)

        checksum = compute_sha256(payload)
        await self.repository.save_document(
            doc_id=doc_id,
            filename=safe_name,
            checksum=checksum,
            file_path=str(dest_path),
            file_size_bytes=len(payload),
            page_count=page_count,
            status="processed",
            warnings=warnings,
            chunks=chunks,
            owner_id=owner_id,
        )

        return DocumentUploadResponse(
            document_id=doc_id,
            filename=safe_name,
            page_count=page_count,
            chunk_count=len(chunks),
            status="processed",
            extraction_warnings=warnings,
        )

    def _chunk_page_text(
        self, doc_id: str, page_number: int, text: str
    ) -> list[DocumentChunkSchema]:
        if len(text) <= self.chunk_size:
            return [
                DocumentChunkSchema(
                    id=f"{doc_id}-p{page_number}-c0",
                    document_id=doc_id,
                    page_number=page_number,
                    chunk_index=0,
                    text=text,
                    char_start=0,
                    char_end=len(text),
                )
            ]

        chunks: list[DocumentChunkSchema] = []
        start = 0
        chunk_idx = 0
        step = max(100, self.chunk_size - self.chunk_overlap)
        while start < len(text):
            end = min(len(text), start + self.chunk_size)
            # Snap cleanly to word boundary when not at end
            if end < len(text):
                last_space = text.rfind(" ", start + 100, end)
                if last_space != -1:
                    end = last_space
            slice_text = text[start:end].strip()
            if slice_text:
                chunks.append(
                    DocumentChunkSchema(
                        id=f"{doc_id}-p{page_number}-c{chunk_idx}",
                        document_id=doc_id,
                        page_number=page_number,
                        chunk_index=chunk_idx,
                        text=slice_text,
                        char_start=start,
                        char_end=end,
                    )
                )
                chunk_idx += 1
            if end >= len(text):
                break
            start = max(start + 1, end - self.chunk_overlap)
        return chunks

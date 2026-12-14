"""Pydantic schemas for PDF document upload and page-aware chunks."""

from datetime import datetime
from pydantic import BaseModel, Field


class DocumentChunkSchema(BaseModel):
    id: str
    document_id: str
    page_number: int
    chunk_index: int
    text: str
    char_start: int = 0
    char_end: int = 0


class DocumentUploadResponse(BaseModel):
    document_id: str
    filename: str
    page_count: int
    chunk_count: int
    status: str
    extraction_warnings: list[str] = Field(default_factory=list)
    created_at: datetime | None = None


class DocumentDetailResponse(DocumentUploadResponse):
    checksum: str
    file_size_bytes: int
    chunks: list[DocumentChunkSchema] = Field(default_factory=list)


class DocumentDeleteResponse(BaseModel):
    document_id: str
    deleted: bool = True

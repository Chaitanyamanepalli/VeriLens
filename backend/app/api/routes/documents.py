"""PDF document upload, inspection, and deletion routes."""

from pathlib import Path

from fastapi import APIRouter, Depends, File, Request, UploadFile
from fastapi.responses import FileResponse

from app.api.deps import get_pdf_service, get_rate_limiter
from app.api.deps_auth import AuthenticatedUser, get_current_user
from app.core.errors import AppError
from app.db.repositories import DocumentRepository
from app.db.saas_repository import SaaSRepository
from app.schemas.document import (
    DocumentDeleteResponse,
    DocumentDetailResponse,
    DocumentUploadResponse,
)
from app.services.saas_service import NotificationService, UsageService

router = APIRouter(prefix="/api/v1/documents", tags=["documents"])


@router.post("", response_model=DocumentUploadResponse)
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> DocumentUploadResponse:
    client_ip = request.client.host if request.client else "local"
    get_rate_limiter().check(f"upload:{client_ip}")

    payload = await file.read()
    usage = UsageService()
    await usage.check_pdf_upload_allowed(current_user.id, len(payload))

    service = get_pdf_service()
    notif = NotificationService()
    try:
        res = await service.process_upload(
            filename=file.filename or "document.pdf",
            content_type=file.content_type,
            payload=payload,
            owner_id=current_user.id,
        )
    except AppError as exc:
        await notif.notify(
            current_user.id,
            "verification",
            "pdf_failed",
            "PDF Processing Failed",
            exc.message,
        )
        raise

    await SaaSRepository().record_usage(
        user_id=current_user.id,
        event_type="pdf_upload",
        storage_bytes_delta=len(payload),
        status="success",
    )
    await notif.notify(
        current_user.id,
        "verification",
        "pdf_uploaded",
        "PDF Uploaded",
        f"'{res.filename}' processed ({res.page_count} pages, {res.chunk_count} chunks).",
        metadata={"document_id": res.document_id},
    )
    return res


@router.get("/{document_id}", response_model=DocumentDetailResponse)
async def get_document(
    document_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> DocumentDetailResponse:
    repo = DocumentRepository()
    doc = await repo.get_document(document_id, owner_id=current_user.id)
    if doc is None:
        raise AppError("DOCUMENT_NOT_FOUND", f"Document '{document_id}' not found.", status_code=404)
    return doc


@router.get("/{document_id}/file")
async def get_document_file(
    document_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> FileResponse:
    repo = DocumentRepository()
    doc = await repo.get_document(document_id, owner_id=current_user.id)
    file_path = await repo.get_document_file_path(document_id, owner_id=current_user.id)
    if doc is None or not file_path or not Path(file_path).exists():
        raise AppError("DOCUMENT_NOT_FOUND", f"Document '{document_id}' not found.", status_code=404)
    return FileResponse(
        path=file_path,
        media_type="application/pdf",
        filename=doc.filename,
        headers={"Content-Disposition": f'inline; filename="{doc.filename}"'},
    )


@router.delete("/{document_id}", response_model=DocumentDeleteResponse)
async def delete_document(
    document_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> DocumentDeleteResponse:
    repo = DocumentRepository()
    doc = await repo.get_document(document_id, owner_id=current_user.id)
    file_path = await repo.delete_document(document_id, owner_id=current_user.id)
    if file_path is None:
        raise AppError("DOCUMENT_NOT_FOUND", f"Document '{document_id}' not found.", status_code=404)
    try:
        path_obj = Path(file_path)
        if path_obj.exists():
            path_obj.unlink()
    except OSError:
        pass
    if doc is not None:
        await SaaSRepository().record_usage(
            user_id=current_user.id,
            event_type="pdf_deleted",
            storage_bytes_delta=-int(doc.file_size_bytes),
            status="success",
        )
    return DocumentDeleteResponse(document_id=document_id, deleted=True)

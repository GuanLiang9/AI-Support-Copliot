"""Document management endpoints."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, BackgroundTasks, File, Request, UploadFile, status

from app.api.deps import AdminUser, CurrentUser, DbSession, client_ip
from app.schemas.document import DocumentList, DocumentPublic
from app.services.audit_service import AuditService
from app.services.document_service import DocumentService
from app.services.ingestion_service import run_ingestion

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("", response_model=DocumentPublic, status_code=status.HTTP_201_CREATED)
async def upload_document(
    db: DbSession,
    admin: AdminUser,
    request: Request,
    background: BackgroundTasks,
    file: UploadFile = File(...),
) -> DocumentPublic:
    """Upload a document (admin only) and kick off async indexing."""
    data = await file.read()
    service = DocumentService(db)
    document = service.create(
        filename=file.filename or "upload",
        content_type=file.content_type or "application/octet-stream",
        data=data,
        uploaded_by=admin.id,
    )
    # Commit so the background task (separate session) can see the row.
    db.commit()

    AuditService(db).record(
        action="document_upload",
        actor_id=admin.id,
        actor_email=admin.email,
        resource_type="document",
        resource_id=document.id,
        ip_address=client_ip(request),
        details={"filename": document.filename, "size_bytes": document.size_bytes},
    )
    background.add_task(run_ingestion, document.id)
    return DocumentPublic.model_validate(document)


@router.get("", response_model=DocumentList)
def list_documents(
    db: DbSession, current_user: CurrentUser, limit: int = 200, offset: int = 0
) -> DocumentList:
    """List all documents (any authenticated user can browse the catalog)."""
    items, total = DocumentService(db).list(limit=limit, offset=offset)
    return DocumentList(
        items=[DocumentPublic.model_validate(d) for d in items], total=total
    )


@router.get("/{document_id}", response_model=DocumentPublic)
def get_document(document_id: uuid.UUID, db: DbSession, current_user: CurrentUser) -> DocumentPublic:
    return DocumentPublic.model_validate(DocumentService(db).get(document_id))


@router.post("/{document_id}/reindex", response_model=DocumentPublic)
def reindex_document(
    document_id: uuid.UUID,
    db: DbSession,
    admin: AdminUser,
    request: Request,
    background: BackgroundTasks,
) -> DocumentPublic:
    service = DocumentService(db)
    document = service.mark_for_reindex(document_id)
    db.commit()
    AuditService(db).record(
        action="document_reindex",
        actor_id=admin.id,
        actor_email=admin.email,
        resource_type="document",
        resource_id=document.id,
        ip_address=client_ip(request),
    )
    background.add_task(run_ingestion, document.id)
    return DocumentPublic.model_validate(document)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: uuid.UUID, db: DbSession, admin: AdminUser, request: Request
):
    # No return annotation: a 204 response must not declare a response body,
    # and FastAPI treats a `-> None` annotation as a (truthy) response model.
    DocumentService(db).delete(document_id)
    AuditService(db).record(
        action="document_delete",
        actor_id=admin.id,
        actor_email=admin.email,
        resource_type="document",
        resource_id=document_id,
        ip_address=client_ip(request),
    )

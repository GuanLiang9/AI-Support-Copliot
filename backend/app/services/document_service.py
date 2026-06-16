"""Document management: upload, list, delete, reindex."""
from __future__ import annotations

import uuid
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import NotFoundError, ValidationError
from app.core.logging import get_logger
from app.models.document import Document, DocumentStatus
from app.repositories.document_repository import DocumentRepository

logger = get_logger(__name__)


class DocumentService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.documents = DocumentRepository(db)

    # ------------------------------------------------------------- Validation
    @staticmethod
    def _validate(filename: str, size: int, content_type: str) -> None:
        suffix = Path(filename).suffix.lower()
        if suffix not in settings.allowed_extensions:
            raise ValidationError(
                f"Unsupported file type '{suffix}'. Allowed: "
                f"{', '.join(settings.allowed_extensions)}"
            )
        if size <= 0:
            raise ValidationError("Uploaded file is empty.")
        if size > settings.max_upload_bytes:
            raise ValidationError(
                f"File exceeds the {settings.max_upload_mb} MB upload limit."
            )

    # ----------------------------------------------------------------- Create
    def create(
        self, *, filename: str, content_type: str, data: bytes, uploaded_by: uuid.UUID
    ) -> Document:
        """Persist the file to disk and create a PENDING document row."""
        self._validate(filename, len(data), content_type)

        upload_dir = Path(settings.upload_dir)
        upload_dir.mkdir(parents=True, exist_ok=True)
        document_id = uuid.uuid4()
        stored_name = f"{document_id}{Path(filename).suffix.lower()}"
        storage_path = upload_dir / stored_name
        storage_path.write_bytes(data)

        document = Document(
            id=document_id,
            filename=filename,
            content_type=content_type,
            size_bytes=len(data),
            storage_path=str(storage_path),
            status=DocumentStatus.PENDING,
            uploaded_by=uploaded_by,
        )
        return self.documents.add(document)

    # ------------------------------------------------------------------- Read
    def get(self, document_id: uuid.UUID) -> Document:
        document = self.documents.get(document_id)
        if not document:
            raise NotFoundError("Document not found")
        return document

    def list(self, *, limit: int = 200, offset: int = 0) -> tuple[list[Document], int]:
        return self.documents.list_all(limit=limit, offset=offset), self.documents.count()

    # ----------------------------------------------------------------- Delete
    def delete(self, document_id: uuid.UUID) -> None:
        document = self.get(document_id)
        path = Path(document.storage_path)
        self.documents.delete(document)  # cascades to chunks via FK
        # Remove the stored file after the row is gone.
        if path.exists():
            try:
                path.unlink()
            except OSError:  # pragma: no cover
                logger.warning("Could not delete file %s", path)

    # --------------------------------------------------------------- Reindex
    def mark_for_reindex(self, document_id: uuid.UUID) -> Document:
        document = self.get(document_id)
        document.status = DocumentStatus.PENDING
        document.error = None
        return document

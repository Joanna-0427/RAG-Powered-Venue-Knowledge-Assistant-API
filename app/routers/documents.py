from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Chunk, Document, Venue
from app.schemas import DocumentCreate, DocumentOut, IndexResult
from app.services.indexing import index_document

router = APIRouter(prefix="/api/v1/documents", tags=["documents"])


@router.post("", response_model=DocumentOut)
def create_document(body: DocumentCreate, db: Session = Depends(get_db)) -> DocumentOut:
    if body.venue_id and db.get(Venue, body.venue_id) is None:
        raise HTTPException(status_code=400, detail="venue_not_found")

    if body.external_id:
        existing = db.execute(
            select(Document).where(Document.external_id == body.external_id)
        ).scalar_one_or_none()
        if existing:
            raise HTTPException(status_code=409, detail="external_id_already_exists")

    doc = Document(
        external_id=body.external_id,
        venue_id=body.venue_id,
        title=body.title,
        content=body.content,
        source_type=body.source_type,
        extra_metadata=body.extra_metadata,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    chunk_count = 0
    if body.index_now:
        chunk_count = index_document(db, doc.id)

    return _to_out(db, doc, chunk_count)


@router.get("", response_model=list[DocumentOut])
def list_documents(
    venue_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[DocumentOut]:
    stmt = select(Document)
    if venue_id:
        stmt = stmt.where(Document.venue_id == venue_id)
    stmt = stmt.order_by(Document.created_at.desc())
    docs = db.scalars(stmt).all()
    return [_to_out(db, d) for d in docs]


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(document_id: uuid.UUID, db: Session = Depends(get_db)) -> DocumentOut:
    doc = db.get(Document, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="not_found")
    return _to_out(db, doc)


@router.post("/{document_id}/index", response_model=IndexResult)
def index_one(document_id: uuid.UUID, db: Session = Depends(get_db)) -> IndexResult:
    try:
        n = index_document(db, document_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="not_found")
    return IndexResult(
        document_id=document_id,
        chunks_created=n,
        message="indexed",
    )


def _to_out(db: Session, doc: Document, chunk_count: int | None = None) -> DocumentOut:
    if chunk_count is None:
        chunk_count = db.execute(
            select(func.count()).select_from(Chunk).where(Chunk.document_id == doc.id)
        ).scalar_one()
    return DocumentOut(
        id=doc.id,
        external_id=doc.external_id,
        venue_id=doc.venue_id,
        title=doc.title,
        source_type=doc.source_type,
        extra_metadata=doc.extra_metadata or {},
        indexed_at=doc.indexed_at,
        created_at=doc.created_at,
        chunk_count=int(chunk_count),
    )

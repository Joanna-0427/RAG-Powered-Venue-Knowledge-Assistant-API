import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Chunk, Document
from app.schemas import ChunkDetail, QueryRequest, QueryResponse
from app.services.rag import run_query

router = APIRouter(prefix="/api/v1", tags=["query"])


@router.post("/query", response_model=QueryResponse)
def query(body: QueryRequest, db: Session = Depends(get_db)) -> QueryResponse:
    return run_query(db, body.question, body.venue_id, body.top_k)


@router.get("/sources/chunks/{chunk_id}", response_model=ChunkDetail)
def get_chunk(chunk_id: uuid.UUID, db: Session = Depends(get_db)) -> ChunkDetail:
    chunk = db.get(Chunk, chunk_id)
    if not chunk:
        raise HTTPException(status_code=404, detail="chunk_not_found")
    doc = db.get(Document, chunk.document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="document_not_found")
    return ChunkDetail(
        chunk_id=chunk.id,
        document_id=doc.id,
        venue_id=doc.venue_id,
        document_title=doc.title or "",
        content=chunk.content,
        chunk_index=chunk.chunk_index,
    )

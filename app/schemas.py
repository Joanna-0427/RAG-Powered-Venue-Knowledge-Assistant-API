from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class VenueOut(BaseModel):
    id: str
    name: str
    city: str | None
    neighborhood: str | None
    capacity: int | None
    venue_type: str | None


class DocumentCreate(BaseModel):
    external_id: str | None = None
    venue_id: str | None = None
    title: str = ""
    content: str = Field(..., min_length=1)
    source_type: str = "unstructured"
    extra_metadata: dict[str, Any] = Field(default_factory=dict)
    index_now: bool = True


class DocumentOut(BaseModel):
    id: UUID
    external_id: str | None
    venue_id: str | None
    title: str
    source_type: str
    extra_metadata: dict[str, Any]
    indexed_at: datetime | None
    created_at: datetime
    chunk_count: int = 0

    model_config = {"from_attributes": True}


class IndexResult(BaseModel):
    document_id: UUID
    chunks_created: int
    message: str


class RebuildResult(BaseModel):
    documents_indexed: int
    total_chunks: int
    message: str


class SourcePassage(BaseModel):
    chunk_id: UUID
    document_id: UUID
    venue_id: str | None
    document_title: str
    excerpt: str
    semantic_score: float = Field(description="Cosine similarity in [0,1]")
    keyword_score: float
    combined_score: float
    rank: int


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=4000)
    venue_id: str | None = Field(
        default=None, description="Optional filter to one venue's materials"
    )
    top_k: int = Field(default=8, ge=1, le=30)


class QueryResponse(BaseModel):
    answer: str
    confidence: float = Field(ge=0, le=1)
    explanation: str
    sources: list[SourcePassage]
    answer_model: str
    retrieval: dict[str, Any]


class ChunkDetail(BaseModel):
    chunk_id: UUID
    document_id: UUID
    venue_id: str | None
    document_title: str
    content: str
    chunk_index: int

    model_config = {"from_attributes": True}


class HealthOut(BaseModel):
    status: str
    database: str
    embedding_model: str

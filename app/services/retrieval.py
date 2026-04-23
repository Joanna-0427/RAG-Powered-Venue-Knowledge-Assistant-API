from __future__ import annotations

import re
import uuid
from dataclasses import dataclass

from sqlalchemy import Select, literal, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Chunk, Document
from app.services.embedder import embed_query


@dataclass(frozen=True)
class RetrievedChunk:
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    venue_id: str | None
    document_title: str
    content: str
    chunk_index: int
    semantic_score: float
    keyword_score: float
    combined_score: float


def _tokenize_question(q: str) -> list[str]:
    q = q.lower()
    return [t for t in re.findall(r"[a-z0-9]+", q) if len(t) > 2]


def _keyword_score(text: str, terms: list[str]) -> float:
    if not terms:
        return 0.0
    tl = text.lower()
    hits = sum(1 for t in terms if t in tl)
    return min(1.0, hits / max(1, len(terms)))


def retrieve_chunks(
    db: Session,
    question: str,
    *,
    venue_id: str | None,
    top_k: int,
    candidate_pool: int = 80,
) -> list[RetrievedChunk]:
    settings = get_settings()
    q_emb = embed_query(question)
    terms = _tokenize_question(question)

    dist = Chunk.embedding.cosine_distance(q_emb)
    sem_expr = (literal(1) - dist).label("sem_score")

    stmt: Select = (
        select(Chunk, Document, sem_expr)
        .join(Document, Document.id == Chunk.document_id)
        .order_by(dist)
        .limit(candidate_pool)
    )
    if venue_id:
        stmt = stmt.where(Document.venue_id == venue_id)

    rows = db.execute(stmt).all()
    if not rows:
        return []

    scored: list[RetrievedChunk] = []
    w = settings.hybrid_semantic_weight
    for chunk, doc, sem_raw in rows:
        sem = float(sem_raw) if sem_raw is not None else 0.0
        kw = _keyword_score(chunk.content, terms)
        combined = w * sem + (1 - w) * kw
        scored.append(
            RetrievedChunk(
                chunk_id=chunk.id,
                document_id=doc.id,
                venue_id=doc.venue_id,
                document_title=doc.title or "",
                content=chunk.content,
                chunk_index=chunk.chunk_index,
                semantic_score=sem,
                keyword_score=kw,
                combined_score=combined,
            )
        )

    scored.sort(key=lambda x: x.combined_score, reverse=True)
    return scored[:top_k]

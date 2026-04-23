from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Chunk, Document, Venue
from app.services.chunker import split_into_chunks
from app.services.embedder import embed_texts


def index_document(db: Session, document_id: uuid.UUID) -> int:
    doc = db.get(Document, document_id)
    if not doc:
        raise ValueError("document_not_found")

    settings = get_settings()
    db.execute(delete(Chunk).where(Chunk.document_id == document_id))

    full_text = f"{doc.title}\n\n{doc.content}" if doc.title else doc.content
    text_chunks = split_into_chunks(
        full_text,
        max_chars=settings.chunk_size_chars,
        overlap_chars=settings.chunk_overlap_chars,
    )
    if not text_chunks:
        doc.indexed_at = datetime.now(timezone.utc)
        db.commit()
        return 0

    vectors = embed_texts([c.text for c in text_chunks])
    for tc, emb in zip(text_chunks, vectors, strict=True):
        db.add(
            Chunk(
                document_id=doc.id,
                chunk_index=tc.index,
                content=tc.text,
                embedding=emb,
            )
        )
    doc.indexed_at = datetime.now(timezone.utc)
    db.commit()
    return len(text_chunks)


def rebuild_all_documents(db: Session) -> tuple[int, int]:
    docs = db.scalars(select(Document)).all()
    total_chunks = 0
    for doc in docs:
        total_chunks += index_document(db, doc.id)
    return len(docs), total_chunks


def upsert_venue_from_payload(db: Session, payload: dict) -> Venue:
    vid = payload["id"]
    existing = db.get(Venue, vid)
    if existing:
        existing.name = payload.get("name", existing.name)
        existing.city = payload.get("city")
        existing.neighborhood = payload.get("neighborhood")
        existing.capacity = payload.get("capacity")
        existing.price_per_head_usd = payload.get("price_per_head_usd")
        existing.venue_type = payload.get("venue_type")
        existing.amenities = payload.get("amenities")
        existing.tags = payload.get("tags")
        existing.description = payload.get("description")
        existing.policies = payload.get("policies")
        existing.raw_json = payload
    else:
        existing = Venue(
            id=vid,
            name=payload["name"],
            city=payload.get("city"),
            neighborhood=payload.get("neighborhood"),
            capacity=payload.get("capacity"),
            price_per_head_usd=payload.get("price_per_head_usd"),
            venue_type=payload.get("venue_type"),
            amenities=payload.get("amenities"),
            tags=payload.get("tags"),
            description=payload.get("description"),
            policies=payload.get("policies"),
            raw_json=payload,
        )
        db.add(existing)
    db.commit()
    return existing


def document_from_venue_structured(db: Session, venue: Venue) -> Document:
    """Create a synthetic document from structured venue JSON for RAG."""
    rj = venue.raw_json or {}
    lines = [
        f"Venue: {venue.name}",
        f"Location: {venue.city or ''} {venue.neighborhood or ''}".strip(),
        f"Capacity: {venue.capacity}" if venue.capacity else "",
        f"Type: {venue.venue_type}" if venue.venue_type else "",
        f"Description: {venue.description or ''}",
        f"Amenities: {', '.join(venue.amenities or [])}",
        f"Tags: {', '.join(venue.tags or [])}",
    ]
    pol = rj.get("policies") or venue.policies or {}
    if pol:
        lines.append(f"Policies: {pol}")
    content = "\n".join(x for x in lines if x)
    ext_id = f"structured_{venue.id}"
    existing = db.execute(
        select(Document).where(Document.external_id == ext_id)
    ).scalar_one_or_none()
    if existing:
        existing.title = f"{venue.name} — structured profile"
        existing.content = content
        existing.venue_id = venue.id
        existing.source_type = "structured"
        db.commit()
        return existing
    doc = Document(
        external_id=ext_id,
        venue_id=venue.id,
        title=f"{venue.name} — structured profile",
        content=content,
        source_type="structured",
        extra_metadata={"origin": "venues.json"},
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc

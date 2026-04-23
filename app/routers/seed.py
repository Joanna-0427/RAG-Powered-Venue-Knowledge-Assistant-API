import json
from pathlib import Path

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Document
from app.schemas import RebuildResult
from app.services.indexing import (
    document_from_venue_structured,
    rebuild_all_documents,
    upsert_venue_from_payload,
)

router = APIRouter(prefix="/api/v1/seed", tags=["seed"])

_ROOT = Path(__file__).resolve().parents[2]
_DATA = _ROOT / "data"


@router.post("/from-sample-data", response_model=RebuildResult)
def seed_sample_data(db: Session = Depends(get_db)) -> RebuildResult:
    venues_path = _DATA / "venues.json"
    docs_path = _DATA / "venue_docs.json"
    if not venues_path.exists() or not docs_path.exists():
        return RebuildResult(
            documents_indexed=0,
            total_chunks=0,
            message="sample_data_files_missing",
        )

    with venues_path.open(encoding="utf-8") as f:
        venues = json.load(f)
    with docs_path.open(encoding="utf-8") as f:
        vdocs = json.load(f)

    for v in venues:
        venue = upsert_venue_from_payload(db, v)
        document_from_venue_structured(db, venue)

    for item in vdocs:
        ext = item.get("doc_id")
        content = item.get("content") or ""
        title = item.get("title") or ""
        existing = db.execute(
            select(Document).where(Document.external_id == ext)
        ).scalar_one_or_none()
        if existing:
            existing.title = title
            existing.content = content
            existing.venue_id = item.get("venue_id")
            existing.source_type = "unstructured"
            db.commit()
        else:
            doc = Document(
                external_id=ext,
                venue_id=item.get("venue_id"),
                title=title,
                content=content,
                source_type="unstructured",
                extra_metadata={"origin": "venue_docs.json"},
            )
            db.add(doc)
            db.commit()

    n_docs, n_chunks = rebuild_all_documents(db)
    return RebuildResult(
        documents_indexed=n_docs,
        total_chunks=n_chunks,
        message="seeded_and_reindexed",
    )

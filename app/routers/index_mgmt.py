from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import RebuildResult
from app.services.indexing import rebuild_all_documents

router = APIRouter(prefix="/api/v1/index", tags=["index"])


@router.post("/rebuild", response_model=RebuildResult)
def rebuild_index(db: Session = Depends(get_db)) -> RebuildResult:
    n_docs, n_chunks = rebuild_all_documents(db)
    return RebuildResult(
        documents_indexed=n_docs,
        total_chunks=n_chunks,
        message="rebuild_complete",
    )

"""POST /api/search — retrieval only, for evaluation and debugging (§6.9). Owner: Sunny (Member 3 – RAG & AI Question Answering)."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.db import get_db
from app.models import User
from app.schemas import SearchRequest, SearchResponse
from app.services import retrieval, versions

router = APIRouter(tags=["search"])


@router.post("/search", response_model=SearchResponse)
def search(body: SearchRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    passages = retrieval.search(
        db, body.query, user, k=body.k, doc_ids=body.doc_ids, include_superseded=body.include_superseded
    )
    passages, notes = versions.resolve(passages, drop_superseded=not body.include_superseded)
    return {
        "passages": passages,
        "version_notes": notes,
        "filtered_restricted": retrieval.count_restricted_matches(db, body.query, user),
    }

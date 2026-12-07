"""Audit log + feedback endpoints (§6.12–6.14, FR-08). Owner: Nisarg (Member 4 – Version Management & Compliance).

GET  /queries                  auditor/admin — paged list (20/page), filter by status and latest rating
GET  /queries/{id}             auditor/admin, or the person who asked — full logged answer + feedback
POST /queries/{id}/feedback    anyone who may view the query — thumbs up/down + optional issue/comment

Replay: passages are stored as chunk ids, so the detail view rebuilds them from the chunks table.
Leak rule: anything from a document the VIEWER can't see (visibility may have changed since, or the
viewer's role differs) is replaced by "[restricted passage]" with no title.
"""
from typing import Literal

from fastapi import APIRouter, Depends, Query as Q
from sqlalchemy import func, select
from sqlalchemy.orm import Session, aliased

from app.auth import get_current_user, require_role
from app.db import get_db
from app.errors import Forbidden, NotFound
from app.models import Chunk, Citation, Document, Feedback, Query, QueryPassage, User
from app.schemas import FeedbackCreated, FeedbackIn, QueryDetail, QueryList
from app.services.access import allowed_visibilities
from app.services.qa import DISCLAIMER

router = APIRouter(tags=["queries"])

PAGE_SIZE = 20
REVIEWER_ROLES = ("auditor", "admin")
HIDDEN = "[restricted passage]"


# ---------- helpers ----------
def _latest_rating_subquery():
    """(query_id, rating) of the most recent feedback per query."""
    latest_id = (select(Feedback.query_id, func.max(Feedback.id).label("fid"))
                 .group_by(Feedback.query_id).subquery())
    fb = aliased(Feedback)
    return (select(latest_id.c.query_id, fb.rating)
            .join(fb, fb.id == latest_id.c.fid).subquery())


def _load_viewable_query(db: Session, query_id: int, viewer: User) -> Query:
    """404 if missing; 403 unless the viewer is an auditor/admin or asked the question."""
    query = db.get(Query, query_id)
    if query is None:
        raise NotFound("query")
    if viewer.role not in REVIEWER_ROLES and query.user_id != viewer.id:
        raise Forbidden("you can only view your own questions")
    return query


def _chunks_with_docs(db: Session, chunk_ids: set[int]) -> dict[int, tuple[Chunk, Document]]:
    if not chunk_ids:
        return {}
    rows = db.query(Chunk, Document).join(Document, Chunk.document_id == Document.id).filter(Chunk.id.in_(chunk_ids))
    return {c.id: (c, d) for c, d in rows}


def _passages_out(rows: list[QueryPassage], chunks: dict, visible: set[str]) -> list[dict]:
    out = []
    for r in sorted(rows, key=lambda r: r.rank):
        base = {"chunk_id": r.chunk_id, "rank": r.rank, "score_rrf": r.score_rrf, "used_in_answer": r.used_in_answer}
        found = chunks.get(r.chunk_id)
        if found is None:
            out.append({**base, "text": "[passage no longer available]"})
        elif found[1].visibility not in visible:
            out.append({**base, "text": HIDDEN})
        else:
            chunk, doc = found
            out.append({**base, "doc_id": doc.id, "doc_title": doc.title, "version": doc.version,
                        "section": chunk.section, "page_start": chunk.page_start, "text": chunk.text})
    return out


def _citations_out(rows: list[Citation], chunks: dict, visible: set[str]) -> list[dict]:
    out = []
    for r in sorted(rows, key=lambda r: r.id):
        if r.chunk_id is None:
            continue
        found = chunks.get(r.chunk_id)
        if found is None or found[1].visibility not in visible:
            out.append({"marker": r.marker, "chunk_id": r.chunk_id, "quote": HIDDEN if found else "", "valid": r.valid})
            continue
        chunk, doc = found
        out.append({"marker": r.marker, "chunk_id": r.chunk_id, "doc_id": doc.id, "doc_title": doc.title,
                    "version": doc.version,
                    "effective_date": doc.effective_date.isoformat() if doc.effective_date else None,
                    "section": chunk.section, "page": chunk.page_start, "quote": r.quote, "valid": r.valid})
    return out


def _visible_doc(db: Session, doc_ids: list[int], visible: set[str]) -> bool:
    if not doc_ids:
        return True
    hidden = db.query(Document.id).filter(Document.id.in_(doc_ids), Document.visibility.not_in(visible)).count()
    return hidden == 0


def _notes_out(db: Session, notes: list[dict], visible: set[str]) -> list[dict]:
    """Version notes name documents; hide the message if any of them is invisible to the viewer."""
    return [n if _visible_doc(db, n.get("doc_ids", []), visible) else {**n, "message": "[restricted]"}
            for n in notes or []]


def _feedback_out(db: Session, query_id: int) -> list[dict]:
    rows = (db.query(Feedback, User.username).join(User, User.id == Feedback.user_id)
            .filter(Feedback.query_id == query_id).order_by(Feedback.id))
    return [{"feedback_id": f.id, "user": name, "rating": f.rating, "issue": f.issue, "comment": f.comment,
             "created_at": f.created_at} for f, name in rows]


# ---------- endpoints ----------
@router.get("/queries", response_model=QueryList)
def list_queries(
    status: Literal["answered", "answered_with_conflict", "abstained"] | None = None,
    rating: Literal["up", "down"] | None = None,
    page: int = Q(default=1, ge=1, le=10_000),
    db: Session = Depends(get_db),
    user: User = Depends(require_role(*REVIEWER_ROLES)),
):
    latest = _latest_rating_subquery()
    stmt = (select(Query, User.username, latest.c.rating)
            .join(User, User.id == Query.user_id)
            .outerjoin(latest, latest.c.query_id == Query.id))
    if status:
        stmt = stmt.where(Query.status == status)
    if rating:
        stmt = stmt.where(latest.c.rating == rating)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.execute(stmt.order_by(Query.created_at.desc(), Query.id.desc())
                      .offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE)).all()
    items = [{"query_id": q.id, "user": username, "question": q.question, "status": q.status,
              "answer_mode": q.answer_mode, "confidence": q.confidence, "rating": r, "created_at": q.created_at}
             for q, username, r in rows]
    return {"items": items, "total": total}


@router.get("/queries/{query_id}", response_model=QueryDetail)
def get_query(query_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    query = _load_viewable_query(db, query_id, user)
    visible = allowed_visibilities(user)
    passage_rows = db.query(QueryPassage).filter(QueryPassage.query_id == query.id).all()
    citation_rows = db.query(Citation).filter(Citation.query_id == query.id).all()
    chunks = _chunks_with_docs(db, {r.chunk_id for r in passage_rows + citation_rows if r.chunk_id is not None})
    citations = _citations_out(citation_rows, chunks, visible)
    answer = query.answer_text
    if any(c["quote"] == HIDDEN for c in citations):
        answer = "[answer hidden — it cites a passage you are not allowed to see]"
    notes = _notes_out(db, query.version_notes, visible)
    asker = db.get(User, query.user_id)
    return {
        "query_id": query.id, "kind": query.kind, "question": query.question,
        "user": asker.username if asker else "unknown", "created_at": query.created_at,
        "status": query.status, "answer_mode": query.answer_mode, "answer": answer,
        "abstain_reason": query.abstain_reason, "citations": citations, "confidence": query.confidence,
        "version_notes": notes,
        "conflicts": [{"message": n["message"], "chunk_ids": n.get("chunk_ids", [])}
                      for n in notes if n.get("kind") == "conflict"],
        "passages": _passages_out(passage_rows, chunks, visible),
        "disclaimer": DISCLAIMER, "latency_ms": query.latency_ms, "model": query.model,
        "feedback": _feedback_out(db, query.id),
    }


@router.post("/queries/{query_id}/feedback", status_code=201, response_model=FeedbackCreated)
def add_feedback(query_id: int, body: FeedbackIn, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    query = _load_viewable_query(db, query_id, user)
    comment = (body.comment or "").strip() or None
    feedback = Feedback(query_id=query.id, user_id=user.id, rating=body.rating, issue=body.issue, comment=comment)
    db.add(feedback)
    db.commit()
    return {"feedback_id": feedback.id}

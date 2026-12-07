"""Hybrid retrieval: BM25 + MiniLM cosine, fused with Reciprocal Rank Fusion (ARCHITECTURE §7.2). Owner: Sunny (Member 3 – RAG & AI Question Answering).

Order of operations (the order is the security guarantee):
  1. Access filter FIRST: only chunks from documents whose visibility the user may see become
     candidates. Restricted chunks never get a rank, never reach the response, the LLM or the logs.
  2. BM25 top-20 and cosine top-20 over the candidates.
  3. RRF: score = sum over both lists of 1 / (60 + rank)  → top-k, at most 3 chunks per document
     (so a document whose title matches the question can't push every other document out).
Superseded versions: when include_superseded is False, the top-k is filled with non-superseded
passages; superseded passages that would have made the top-k are appended after them so the
version resolver can say "v1.0 also matches but is superseded" — it then drops them.
"""
import numpy as np
from sqlalchemy.orm import Session

from app.models import Chunk, Document, User
from app.services.access import allowed_visibilities
from app.services.bm25_index import get_index
from app.types import Passage

RRF_K = 60
POOL = 20  # candidates taken from each ranker before fusion
MAX_PER_DOC = 3  # diversity: one document whose title matches the question can't fill the whole top-k


def _candidate_mask(db: Session, index, user: User, doc_ids: list[int] | None) -> np.ndarray:
    """Boolean mask over index rows: True = this user may see the chunk (and it's in doc_ids, if given)."""
    q = (
        db.query(Chunk.id)
        .join(Document, Chunk.document_id == Document.id)
        .filter(Document.visibility.in_(allowed_visibilities(user)))
    )
    if doc_ids:
        q = q.filter(Document.id.in_(doc_ids))
    allowed_ids = np.fromiter((r.id for r in q), dtype=np.int64)
    return np.isin(index.chunk_ids, allowed_ids)


def _top(scores: np.ndarray, mask: np.ndarray, n: int, min_score: float) -> list[int]:
    """Row positions of the n best candidates with score > min_score, best first."""
    positions = np.where(mask & (scores > min_score))[0]
    return positions[np.argsort(-scores[positions], kind="stable")][:n].tolist()


def _rrf(*rankings: list[int]) -> dict[int, float]:
    fused: dict[int, float] = {}
    for ranking in rankings:
        for rank, pos in enumerate(ranking, start=1):
            fused[pos] = fused.get(pos, 0.0) + 1.0 / (RRF_K + rank)
    return fused


def _to_passages(db: Session, ordered: list[tuple[int, float, float, float]]) -> list[Passage]:
    """ordered = [(chunk_id, rrf, bm25, cosine)] → Passage dicts with document metadata, in the same order."""
    ids = [cid for cid, *_ in ordered]
    rows = {c.id: (c, d) for c, d in db.query(Chunk, Document).join(Document).filter(Chunk.id.in_(ids)).all()}
    passages: list[Passage] = []
    for rank, (cid, rrf, bm25, cos) in enumerate(ordered, start=1):
        chunk, doc = rows[cid]
        passages.append(Passage(
            chunk_id=chunk.id, doc_id=doc.id, doc_title=doc.title, family=doc.family, version=doc.version,
            effective_date=doc.effective_date.isoformat() if doc.effective_date else None,
            status=doc.status, visibility=doc.visibility, section=chunk.section,
            page_start=chunk.page_start, page_end=chunk.page_end, text=chunk.text,
            score_bm25=round(bm25, 4), score_vec=round(cos, 4), score_rrf=round(rrf, 5), rank=rank,
        ))
    return passages


def _diversify(db: Session, ordered: list[tuple[int, float, float, float]], k: int) -> list[tuple[int, float, float, float]]:
    """Best-first top-k with at most MAX_PER_DOC chunks per document; if fewer than k documents
    qualify, the remaining slots are filled with the next best chunks, placed after the diverse ones."""
    ids = [cid for cid, *_ in ordered]
    doc_of = dict(db.query(Chunk.id, Chunk.document_id).filter(Chunk.id.in_(ids)).all()) if ids else {}
    picked, overflow, per_doc = [], [], {}
    for o in ordered:
        doc = doc_of.get(o[0])
        if per_doc.get(doc, 0) < MAX_PER_DOC:
            per_doc[doc] = per_doc.get(doc, 0) + 1
            picked.append(o)
        else:
            overflow.append(o)
        if len(picked) == k:
            break
    return picked + overflow[: k - len(picked)]  # extra chunks go after the other documents


def _superseded_ids(db: Session, chunk_ids: list[int]) -> set[int]:
    if not chunk_ids:
        return set()
    rows = db.query(Chunk.id).join(Document).filter(Chunk.id.in_(chunk_ids), Document.status == "superseded")
    return {r.id for r in rows}


def search(
    db: Session,
    query: str,
    user: User,
    k: int = 8,
    doc_ids: list[int] | None = None,
    include_superseded: bool = False,
) -> list[Passage]:
    index = get_index(db)
    if not len(index) or not query.strip():
        return []
    mask = _candidate_mask(db, index, user, doc_ids)  # step 1: access filter before any scoring
    if not mask.any():
        return []

    bm25 = index.bm25_scores(query)
    cosine = index.cosine_scores(query)
    rankings = [_top(bm25, mask, POOL, 0.0)]
    if cosine is not None:
        rankings.append(_top(cosine, mask, POOL, 0.0))
    fused = sorted(_rrf(*rankings).items(), key=lambda kv: -kv[1])
    cos = cosine if cosine is not None else np.zeros(len(index), dtype=np.float32)
    ordered = [(int(index.chunk_ids[pos]), score, float(bm25[pos]), float(cos[pos])) for pos, score in fused]

    if include_superseded:
        return _to_passages(db, _diversify(db, ordered, k))
    old = _superseded_ids(db, [cid for cid, *_ in ordered])
    current = _diversify(db, [o for o in ordered if o[0] not in old], k)
    # superseded hits that outranked the last current passage → kept for the resolver's version note
    cutoff = current[-1][1] if current else 0.0
    stale = [o for o in ordered if o[0] in old and o[1] >= cutoff][:3]
    return _to_passages(db, current + stale)


def count_restricted_matches(db: Session, query: str, user: User) -> int:
    """How many restricted chunks the user can't see would compete for this query. Number only.

    A hidden chunk counts when its BM25 score is > 0 and at least as high as the best chunk the user
    CAN see (so generic words like "policy" don't make every question look restricted).
    0 for auditors/admins (they can see restricted documents).
    """
    if "restricted" in allowed_visibilities(user):
        return 0
    index = get_index(db)
    if not len(index):
        return 0
    visible = _candidate_mask(db, index, user, None)
    bm25 = index.bm25_scores(query)
    best_visible = float(bm25[visible].max()) if visible.any() else 0.0
    hidden = ~visible
    return int(np.count_nonzero(hidden & (bm25 > 0) & (bm25 >= best_visible)))

"""In-memory BM25 index over all chunks (ARCHITECTURE §7.2). Owner: Sunny.

Built lazily on first search and rebuilt after any upload/delete (invalidate()). At policy-library
scale (thousands of chunks) a full rebuild takes milliseconds, so no incremental index is needed.
"""
import re
import threading

from rank_bm25 import BM25Okapi

_TOKEN = re.compile(r"[a-z0-9]+(?:[.,][0-9]+)*")
_STOP = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does", "for", "from", "how", "i", "in",
    "is", "it", "its", "may", "must", "of", "on", "or", "our", "should", "that", "the", "their", "there",
    "this", "to", "was", "what", "when", "where", "which", "who", "will", "with", "within", "you", "your",
}

_lock = threading.Lock()
_index: "Bm25Index | None" = None


def tokenize(text: str) -> list[str]:
    """Lowercase, alphanumeric tokens; numbers kept whole ("2,000", "1.5"); stop words removed."""
    tokens = [t.replace(",", "") for t in _TOKEN.findall(text.lower())]
    return [t for t in tokens if t not in _STOP]


class Bm25Index:
    def __init__(self, chunk_ids: list[int], texts: list[str]):
        self.chunk_ids = chunk_ids
        self.position = {cid: i for i, cid in enumerate(chunk_ids)}
        self.bm25 = BM25Okapi([tokenize(t) or ["_empty_"] for t in texts]) if texts else None

    def scores(self, query: str) -> list[float]:
        if self.bm25 is None:
            return []
        return list(self.bm25.get_scores(tokenize(query)))


def invalidate() -> None:
    global _index
    with _lock:
        _index = None


def get_index(db) -> Bm25Index:
    """Index over ALL chunks; callers filter by visibility before using scores."""
    global _index
    with _lock:
        if _index is None:
            from app.models import Chunk, Document

            rows = (
                db.query(Chunk.id, Chunk.section, Chunk.text, Document.title)
                .join(Document, Chunk.document_id == Document.id)
                .order_by(Chunk.id)
                .all()
            )
            _index = Bm25Index([r.id for r in rows], [f"{r.title} {r.section} {r.text}" for r in rows])
        return _index

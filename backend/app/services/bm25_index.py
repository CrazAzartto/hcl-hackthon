"""In-memory search index over all chunks: BM25 (keywords) + embedding matrix (meaning). Owner: Sunny (Member 3 – RAG & AI Question Answering).

Built lazily on first search and rebuilt after any upload/delete (invalidate()). At policy-library
scale (thousands of chunks) a full rebuild takes milliseconds, so no incremental index is needed.
The index holds ALL chunks; retrieval applies the access filter BEFORE looking at any score.
"""
import re
import threading

import numpy as np
from rank_bm25 import BM25Okapi

from app.services import embeddings

_TOKEN = re.compile(r"[a-z0-9]+(?:[.,][0-9]+)*")
_STOP = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does", "for", "from", "how", "i", "in",
    "is", "it", "its", "may", "must", "of", "on", "or", "our", "should", "that", "the", "their", "there",
    "this", "to", "was", "what", "when", "where", "which", "who", "will", "with", "within", "you", "your",
}

_lock = threading.Lock()
_index: "ChunkIndex | None" = None


def tokenize(text: str) -> list[str]:
    """Lowercase, alphanumeric tokens; numbers kept whole ("2,000" -> "2000", "1.5"); stop words removed;
    plurals folded ("meals" -> "meal", "policies" -> "policy") so a question's "meal" matches "Meals"."""
    tokens = [t.replace(",", "") for t in _TOKEN.findall(text.lower())]
    return [_fold(t) for t in tokens if t not in _STOP]


def _fold(token: str) -> str:
    if token[0].isdigit():
        return token
    if len(token) > 4 and token.endswith("ies"):
        return token[:-3] + "y"
    if len(token) > 3 and token.endswith("s") and not token.endswith("ss"):
        return token[:-1]
    return token


class ChunkIndex:
    def __init__(self, chunk_ids: list[int], texts: list[str], vectors: np.ndarray):
        self.chunk_ids = np.array(chunk_ids, dtype=np.int64)
        self.bm25 = BM25Okapi([tokenize(t) or ["_empty_"] for t in texts]) if texts else None
        self.vectors = vectors  # (n, 384), rows of zeros when no embedding

    def __len__(self) -> int:
        return len(self.chunk_ids)

    def bm25_scores(self, query: str) -> np.ndarray:
        if self.bm25 is None or not tokenize(query):
            return np.zeros(len(self), dtype=np.float32)
        return np.asarray(self.bm25.get_scores(tokenize(query)), dtype=np.float32)

    def cosine_scores(self, query: str) -> np.ndarray | None:
        """None when embeddings are unavailable (BM25-only fallback)."""
        if not len(self) or not embeddings.available() or not self.vectors.any():
            return None
        q = embeddings.encode([query])[0]
        return self.vectors @ q  # vectors are L2-normalised → dot product = cosine


def invalidate() -> None:
    global _index
    with _lock:
        _index = None


def get_index(db) -> ChunkIndex:
    global _index
    with _lock:
        if _index is None:
            from app.models import Chunk, Document

            rows = (
                db.query(Chunk.id, Chunk.section, Chunk.text, Chunk.embedding, Document.title)
                .join(Document, Chunk.document_id == Document.id)
                .order_by(Chunk.id)
                .all()
            )
            vectors = (
                np.vstack([embeddings.from_blob(r.embedding) for r in rows])
                if rows else np.zeros((0, embeddings.DIM), dtype=np.float32)
            )
            _index = ChunkIndex([r.id for r in rows], [f"{r.title} {r.section} {r.text}" for r in rows], vectors)
        return _index

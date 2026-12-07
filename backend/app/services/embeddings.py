"""Sentence embeddings with all-MiniLM-L6-v2 (local, free, 384-d). Owner: Sunny (Member 3 – RAG & AI Question Answering).

The model is loaded once (lazy singleton). If it can't load (no internet on first
run, or DISABLE_EMBEDDINGS=true) we fall back to BM25-only retrieval and
/health reports embedding_model: "fallback".
"""
import logging
import threading

import numpy as np

from app.config import settings

log = logging.getLogger("policylens.embeddings")

DIM = 384
_model = None
_state = "not_loaded"  # not_loaded | loaded | fallback
_lock = threading.Lock()


def _load():
    global _model, _state
    with _lock:
        if _state != "not_loaded":
            return _model
        if settings.disable_embeddings:
            _state = "fallback"
            return None
        try:
            from sentence_transformers import SentenceTransformer

            try:  # cached copy first: no network round-trips, works offline at the demo
                _model = SentenceTransformer(settings.embedding_model, cache_folder=settings.models_cache,
                                             device="cpu", local_files_only=True)
            except Exception:  # noqa: BLE001 — first run: download once into models_cache
                _model = SentenceTransformer(settings.embedding_model, cache_folder=settings.models_cache, device="cpu")
            _state = "loaded"
        except Exception:  # noqa: BLE001 — any failure means "run without embeddings"
            log.exception("could not load embedding model — using BM25-only retrieval")
            _state = "fallback"
        return _model


def status() -> str:
    return _state


def available() -> bool:
    return _load() is not None


def encode(texts: list[str]) -> np.ndarray:
    """(n, 384) float32, L2-normalised. Returns zeros if the model is unavailable."""
    model = _load()
    if model is None or not texts:
        return np.zeros((len(texts), DIM), dtype=np.float32)
    vecs = model.encode(texts, batch_size=32, normalize_embeddings=True, show_progress_bar=False)
    return np.asarray(vecs, dtype=np.float32)


def to_blob(vec: np.ndarray) -> bytes:
    return np.asarray(vec, dtype=np.float32).tobytes()


def from_blob(blob: bytes | None) -> np.ndarray:
    if not blob:
        return np.zeros(DIM, dtype=np.float32)
    return np.frombuffer(blob, dtype=np.float32)

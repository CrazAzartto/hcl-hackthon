"""PolicyLens API — FastAPI modular monolith. Run: uvicorn app.main:app --reload (from backend/). Owner: Monika (Member 1 – Backend & System Integration)."""
import logging
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, text

from app.config import settings
from app.db import SessionLocal, init_db
from app.errors import register_error_handlers
from app.models import Chunk, Document
from app.routers import ask, auth, compare, documents, metrics, queries, search
from app.services import embeddings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    embeddings.available()  # load MiniLM at startup so the first upload/search isn't slow
    yield


app = FastAPI(title="PolicyLens API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
register_error_handlers(app)

api = APIRouter(prefix="/api")


@api.get("/health", tags=["health"])
def health():
    db_status, n_docs, n_chunks = "ok", 0, 0
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
            n_docs = db.query(func.count(Document.id)).scalar() or 0
            n_chunks = db.query(func.count(Chunk.id)).scalar() or 0
    except Exception:  # noqa: BLE001
        db_status = "error"
    return {
        "status": "ok" if db_status == "ok" else "degraded",
        "db": db_status,
        "llm": "configured" if settings.llm_enabled else "disabled",
        "embedding_model": embeddings.status(),
        "documents": n_docs,
        "chunks": n_chunks,
    }


# Sunny
api.include_router(auth.router)
api.include_router(documents.router)
api.include_router(search.router)
# Monika
api.include_router(ask.router)
api.include_router(compare.router)
api.include_router(queries.router)
api.include_router(metrics.router)

app.include_router(api)

"""Database engine + session. SQLite for the demo; set DATABASE_URL for PostgreSQL. Owner: Monika (Member 1 – Backend & System Integration)."""
from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

def normalize_url(url: str) -> str:
    """Hosted Postgres (Neon / Vercel) hands out `postgres://` or `postgresql://` URLs; SQLAlchemy needs
    the driver name, so point them at psycopg 3. SQLite and explicit `postgresql+driver://` pass through."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


DATABASE_URL = normalize_url(settings.database_url_unpooled or settings.database_url)
_connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
# pool_pre_ping: serverless instances sleep, and Neon closes idle connections — test before use.
engine = create_engine(DATABASE_URL, connect_args=_connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Iterator[Session]:
    """FastAPI dependency: one session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from app import models  # noqa: F401  (registers tables)

    Base.metadata.create_all(bind=engine)

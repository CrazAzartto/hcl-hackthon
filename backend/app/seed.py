"""Reset the database, create demo users and ingest the corpus. Run from backend/: python -m app.seed Owner: Monika (Member 1 – Backend & System Integration).

Corpus: data/corpus/ + data/corpus_manifest.json — our 12 synthetic docs (ARCHITECTURE §9: versions,
conflict, restricted, injection, unknown version, future-dated version). Generate it first with
python data/make_corpus.py. Documents are ingested oldest effective date first, so the supersede
rule marks old versions correctly.
"""
import json
import shutil
from datetime import date
from pathlib import Path

from app.auth import hash_password
from app.config import settings
from app.db import Base, SessionLocal, engine
from app.models import User
from app.services.ingest import IngestMeta, ingest_bytes

DEMO_USERS = [("emp1", "emp123", "employee"), ("aud1", "aud123", "auditor"), ("admin", "admin123", "admin")]
DATA = Path(__file__).resolve().parents[2] / "data"


def reset_db() -> None:
    from app import models  # noqa: F401

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    shutil.rmtree(settings.upload_dir, ignore_errors=True)


def create_users(db) -> int:
    for username, password, role in DEMO_USERS:
        db.add(User(username=username, password_hash=hash_password(password), role=role))
    db.commit()
    return db.query(User).filter(User.username == "admin").one().id


def _date(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None


def our_corpus() -> list[tuple[Path, IngestMeta]]:
    manifest = DATA / "corpus_manifest.json"
    if not manifest.exists():
        return []
    items = []
    for row in json.loads(manifest.read_text(encoding="utf-8")):
        items.append((DATA / "corpus" / row["file"], IngestMeta(
            title=row["title"], family=row["family"], version=row["version"],
            effective_date=_date(row["effective_date"]),
            status=row["status"] if row["status"] != "unknown" else "approved",
            visibility=row["visibility"],
        )))
    return items


def ingest_all(db, admin_id: int) -> None:
    items = our_corpus()
    items.sort(key=lambda it: (it[1].effective_date is None, it[1].effective_date or date.max))
    for path, meta in items:
        result = ingest_bytes(db, path.read_bytes(), path.name, meta, admin_id)
        doc = result.document
        flag = f"  superseded {result.superseded_doc_ids}" if result.superseded_doc_ids else ""
        print(f"  [{doc.id:>2}] {doc.title} v{doc.version or '?'} ({doc.status}, {doc.visibility}) "
              f"{len(doc.chunks)} chunks{flag}")


SEED_LOCK_ID = 727_001  # any constant; Postgres advisory lock so two cold starts don't seed twice


def apply_admin_password() -> bool:
    """If ADMIN_PASSWORD is set, make it the "admin" account's password (so a deployment does not keep
    the publicly documented demo password). Returns True if the password was changed."""
    from app.auth import verify_password

    new = settings.admin_password.strip()
    if not new:
        return False
    with SessionLocal() as db:
        admin = db.query(User).filter(User.username == "admin").first()
        if admin is None or verify_password(new, admin.password_hash):
            return False
        admin.password_hash = hash_password(new)
        db.commit()
        return True


def seed_if_empty() -> bool:
    """Deployment start-up (AUTO_SEED=true): create tables, then users + corpus only if there are no users.
    Never drops anything, so it is safe on every cold start. Returns True if it seeded."""
    from sqlalchemy import text

    from app.db import init_db

    is_pg = engine.dialect.name == "postgresql"
    with engine.connect() as lock:
        if is_pg:
            # Lock BEFORE creating tables: two cold-starting instances racing on CREATE TABLE
            # fail with a duplicate pg_type error.
            lock.execute(text("SELECT pg_advisory_lock(:k)"), {"k": SEED_LOCK_ID})
            lock.commit()
        try:
            init_db()
            with SessionLocal() as db:
                if db.query(User).count():
                    return False
                admin_id = create_users(db)
                ingest_all(db, admin_id)
                return True
        finally:
            if is_pg:
                lock.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": SEED_LOCK_ID})


def main() -> None:
    reset_db()
    with SessionLocal() as db:
        admin_id = create_users(db)
        print(f"Users: " + ", ".join(f"{u}/{p} ({r})" for u, p, r in DEMO_USERS))
        ingest_all(db, admin_id)


if __name__ == "__main__":
    main()

"""Reset the database, create demo users and ingest both corpora. Run from backend/: python -m app.seed

Corpora:
  1. data/corpus/ + data/corpus_manifest.json      — our 12 synthetic docs (restricted, conflict, injection, unknown version)
  2. data/sample_documents/ + data/sample_documents_src/*.md headers — 32 Nexora docs (MIT sample data)
Documents are ingested oldest effective date first, so the supersede rule marks old versions correctly.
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
SAMPLE_STATUS = {"current": "approved", "superseded": "superseded", "draft": "draft"}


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


def _front_matter(md: Path) -> dict:
    text = md.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return {}
    header = text.split("---", 2)[1]
    meta = {}
    for line in header.strip().splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            meta[key.strip()] = value.strip()
    return meta


def sample_corpus() -> list[tuple[Path, IngestMeta]]:
    src = DATA / "sample_documents_src"
    if not src.exists():
        return []
    items = []
    for md in sorted(src.glob("*.md")):
        meta = _front_matter(md)
        path = DATA / "sample_documents" / meta.get("file", "")
        if not meta.get("file") or not path.exists():
            continue
        items.append((path, IngestMeta(
            title=meta.get("title"),
            family=meta.get("doc_id") or meta.get("title"),  # versions of one policy share a doc_id
            version=meta.get("version"),
            effective_date=_date(meta.get("effective_date")),
            status=SAMPLE_STATUS.get(meta.get("status", "").lower(), "approved"),
            visibility="internal",
        )))
    return items


def ingest_all(db, admin_id: int) -> None:
    items = our_corpus() + sample_corpus()
    items.sort(key=lambda it: (it[1].effective_date is None, it[1].effective_date or date.max))
    for path, meta in items:
        result = ingest_bytes(db, path.read_bytes(), path.name, meta, admin_id)
        doc = result.document
        flag = f"  superseded {result.superseded_doc_ids}" if result.superseded_doc_ids else ""
        print(f"  [{doc.id:>2}] {doc.title} v{doc.version or '?'} ({doc.status}, {doc.visibility}) "
              f"{len(doc.chunks)} chunks{flag}")


def main() -> None:
    reset_db()
    with SessionLocal() as db:
        admin_id = create_users(db)
        print(f"Users: " + ", ".join(f"{u}/{p} ({r})" for u, p, r in DEMO_USERS))
        ingest_all(db, admin_id)


if __name__ == "__main__":
    main()

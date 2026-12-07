"""Document ingestion pipeline (ARCHITECTURE §7.1). Owner: Gayathri (Member 2 – Document Processing & Ingestion).

validate → duplicate check → store file → extract text → metadata → sections → chunks
→ embeddings → save → supersede older versions → refresh BM25 index.
"""
import hashlib
import re
import uuid
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import settings
from app.errors import ApiError
from app.models import Chunk, Document
from app.services import bm25_index, embeddings
from app.services.chunker import chunk_sections
from app.services.parsers import Line, page_count, parse
from app.services.sections import detect_sections

ALLOWED_TYPES = {"pdf", "docx", "txt"}
MAGIC = {"pdf": b"%PDF", "docx": b"PK\x03\x04"}
UNKNOWN_VERSION_WARNING = "Version or effective date not found — answers from this document will be flagged."

_VERSION_RE = re.compile(r"\bVersion[:\s]+v?(\d+(?:\.\d+)*)", re.IGNORECASE)
_DATE_RE = re.compile(r"\bEffective(?:\s+Date)?[:\s]+(\d{4}-\d{2}-\d{2})", re.IGNORECASE)


@dataclass
class IngestMeta:
    title: str | None = None
    family: str | None = None
    version: str | None = None
    effective_date: date | None = None
    status: str = "approved"  # approved | draft | superseded
    visibility: str = "internal"  # public | internal | restricted


@dataclass
class IngestResult:
    document: Document
    sections: list[str]
    superseded_doc_ids: list[int] = field(default_factory=list)


def _validation(message: str, field_name: str = "file") -> ApiError:
    return ApiError(422, "VALIDATION_ERROR", message, [{"field": field_name}])


def validate_file(data: bytes, file_name: str) -> str:
    """Return the file type, or raise 422. Checks extension, size and magic bytes."""
    ext = Path(file_name).suffix.lower().lstrip(".")
    if ext not in ALLOWED_TYPES:
        raise _validation("file type must be pdf, docx or txt")
    if not data:
        raise _validation("file is empty")
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise _validation(f"file is larger than {settings.max_upload_mb} MB")
    if ext in MAGIC and not data.startswith(MAGIC[ext]):
        raise _validation(f"file content is not a valid {ext.upper()} file")
    if ext == "txt" and b"\x00" in data[:4096]:
        raise _validation("text file contains binary data")
    return ext


def extract_metadata(lines: list[Line]) -> tuple[str | None, date | None]:
    """Fallback when the form gives no version/date: regex over the first lines of the document."""
    head = " ".join(l.text for l in lines[:20])
    version = m.group(1) if (m := _VERSION_RE.search(head)) else None
    eff = None
    if m := _DATE_RE.search(head):
        try:
            eff = date.fromisoformat(m.group(1))
        except ValueError:
            eff = None
    return version, eff


def _supersede(db: Session, doc: Document) -> list[int]:
    """New approved + already effective doc → older approved docs of the same family become superseded.
    If a newer approved, effective version already exists, the new doc itself is superseded."""
    if doc.status != "approved" or doc.effective_date is None:
        return []
    today = date.today()
    if doc.effective_date > today:
        return []  # future-dated versions supersede nothing until they take effect
    siblings = (
        db.query(Document)
        .filter(Document.family == doc.family, Document.id != doc.id, Document.status == "approved")
        .all()
    )
    superseded = []
    for other in siblings:
        if other.effective_date is None or other.effective_date > today:
            continue
        if other.effective_date < doc.effective_date:
            other.status = "superseded"
            superseded.append(other.id)
        elif other.effective_date > doc.effective_date:
            doc.status = "superseded"
            doc.ingest_warnings = [*doc.ingest_warnings, f"A newer approved version exists (document {other.id})."]
    return superseded


def ingest_bytes(db: Session, data: bytes, file_name: str, meta: IngestMeta, user_id: int | None) -> IngestResult:
    file_type = validate_file(data, file_name)
    sha = hashlib.sha256(data).hexdigest()
    existing = db.query(Document).filter(Document.file_sha256 == sha).first()
    if existing:
        raise ApiError(409, "CONFLICT", f"this file was already uploaded as document {existing.id}",
                       [{"existing_id": existing.id}])

    try:
        lines = parse(data, file_type)
    except ValueError as exc:
        raise ApiError(422, "UNPROCESSABLE_DOCUMENT", str(exc))
    if not lines:
        raise ApiError(422, "UNPROCESSABLE_DOCUMENT", "no extractable text (scanned PDF? OCR is not supported)")

    warnings: list[str] = []
    found_version, found_date = extract_metadata(lines)
    version = meta.version or found_version
    effective = meta.effective_date or found_date
    status = meta.status
    if not version or not effective:
        status = "unknown"
        warnings.append(UNKNOWN_VERSION_WARNING)

    sections = detect_sections(lines)
    drafts = chunk_sections(sections)
    title = meta.title or Path(file_name).stem
    family = meta.family or title

    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}.{file_type}"
    (upload_dir / stored_name).write_bytes(data)

    doc = Document(
        title=title, family=family, version=version, effective_date=effective, status=status,
        visibility=meta.visibility, file_name=Path(file_name).name, stored_name=stored_name,
        file_type=file_type, file_sha256=sha, page_count=page_count(lines), uploaded_by=user_id,
        ingest_warnings=warnings,
    )
    label = f"{title} v{version}" if version else title
    vectors = embeddings.encode([f"{label} — {d.section}: {d.text}" for d in drafts])
    for i, (draft, vec) in enumerate(zip(drafts, vectors)):
        doc.chunks.append(Chunk(
            ordinal=i, section=draft.section, section_number=draft.section_number,
            page_start=draft.page_start, page_end=draft.page_end, text=draft.text,
            char_count=len(draft.text), embedding=embeddings.to_blob(vec) if embeddings.available() else None,
        ))
    db.add(doc)
    db.flush()
    superseded = _supersede(db, doc)
    db.commit()
    bm25_index.invalidate()
    return IngestResult(doc, [s.section for s in sections], superseded)

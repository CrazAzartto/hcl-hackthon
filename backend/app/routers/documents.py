"""Document library endpoints (ARCHITECTURE §6.3–6.8). Owner: Gayathri (Member 2 – Document Processing & Ingestion).

S0: read endpoints work on whatever is in the DB; upload/patch/delete land in S2/S8.
"""
from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from sqlalchemy.orm import Session

from app.auth import get_current_user, require_role
from app.config import settings
from app.db import get_db
from app.errors import ApiError, Forbidden, NotFound
from app.models import Document, User
from app.schemas import (ChunkList, ChunkOut, DocumentCreated, DocumentDetail, DocumentList, DocumentOut,
                         DocumentPatch, FamilyOut, FamilyVersion, SectionInfo)
from app.services import bm25_index
from app.services.access import allowed_visibilities, can_view
from app.services.ingest import IngestMeta, ingest_bytes

router = APIRouter(tags=["documents"])


def to_out(doc: Document) -> dict:
    return dict(
        id=doc.id, title=doc.title, family=doc.family, version=doc.version, effective_date=doc.effective_date,
        status=doc.status, visibility=doc.visibility, file_name=doc.file_name, file_type=doc.file_type,
        page_count=doc.page_count, chunk_count=len(doc.chunks), created_at=doc.created_at,
        ingest_warnings=doc.ingest_warnings or [],
    )


def get_visible_doc(db: Session, doc_id: int, user: User) -> Document:
    doc = db.get(Document, doc_id)
    if doc is None:
        raise NotFound("document")
    if not can_view(user, doc.visibility):
        raise Forbidden()
    return doc


@router.post("/documents", status_code=201, response_model=DocumentCreated)
async def upload_document(
    file: UploadFile = File(...),
    title: str = Form(..., min_length=1, max_length=200),
    family: str = Form(..., min_length=1, max_length=200),
    version: str | None = Form(default=None, max_length=32),
    effective_date: date | None = Form(default=None),
    status: Literal["approved", "draft", "superseded"] = Form(default="approved"),
    visibility: Literal["public", "internal", "restricted"] = Form(default="internal"),
    db: Session = Depends(get_db),
    user: User = Depends(require_role("admin")),
):
    data = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    meta = IngestMeta(title=title.strip(), family=family.strip(), version=(version or "").strip() or None,
                      effective_date=effective_date, status=status, visibility=visibility)
    result = ingest_bytes(db, data, file.filename or "upload", meta, user.id)
    return {**to_out(result.document), "sections": result.sections, "superseded_doc_ids": result.superseded_doc_ids}


@router.get("/documents", response_model=DocumentList)
def list_documents(
    family: str | None = None,
    status: str | None = None,
    q: str | None = Query(default=None, max_length=200),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(Document).filter(Document.visibility.in_(allowed_visibilities(user)))
    if family:
        query = query.filter(Document.family == family)
    if status:
        query = query.filter(Document.status == status)
    if q:
        query = query.filter(Document.title.ilike(f"%{q}%"))
    docs = query.order_by(Document.family, Document.effective_date.desc()).all()
    return {"items": [to_out(d) for d in docs]}


@router.get("/documents/{doc_id}", response_model=DocumentDetail)
def get_document(doc_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    doc = get_visible_doc(db, doc_id, user)
    sections: list[SectionInfo] = []
    for c in doc.chunks:
        if sections and sections[-1].section == c.section:
            sections[-1].chunk_ids.append(c.id)
            sections[-1].page_end = c.page_end
        else:
            sections.append(SectionInfo(section=c.section, page_start=c.page_start, page_end=c.page_end, chunk_ids=[c.id]))
    return {**to_out(doc), "sections": sections}


@router.get("/documents/{doc_id}/chunks", response_model=ChunkList)
def get_chunks(
    doc_id: int, section: str | None = None, db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    doc = get_visible_doc(db, doc_id, user)
    chunks = [c for c in doc.chunks if section is None or c.section == section]
    return {"items": [ChunkOut(chunk_id=c.id, section=c.section, section_number=c.section_number,
                               page_start=c.page_start, page_end=c.page_end, text=c.text) for c in chunks]}


@router.get("/families", response_model=list[FamilyOut])
def list_families(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    docs = (
        db.query(Document)
        .filter(Document.visibility.in_(allowed_visibilities(user)))
        .order_by(Document.family, Document.effective_date)
        .all()
    )
    families: dict[str, list[FamilyVersion]] = {}
    for d in docs:
        families.setdefault(d.family, []).append(
            FamilyVersion(id=d.id, version=d.version, effective_date=d.effective_date, status=d.status, visibility=d.visibility)
        )
    return [FamilyOut(family=f, versions=v) for f, v in families.items()]


@router.patch("/documents/{doc_id}", response_model=DocumentOut)
def patch_document(
    doc_id: int, body: DocumentPatch, db: Session = Depends(get_db), user: User = Depends(require_role("admin"))
):
    """Admin correction of metadata (e.g. mark superseded, change visibility). Unset fields are left alone."""
    doc = db.get(Document, doc_id)
    if doc is None:
        raise NotFound("document")
    changes = body.model_dump(exclude_unset=True)
    if not changes:
        raise ApiError(422, "VALIDATION_ERROR", "nothing to update")
    for field_name, value in changes.items():
        setattr(doc, field_name, value)
    db.commit()
    bm25_index.invalidate()  # title / visibility are part of the index and the access filter
    return to_out(doc)


@router.delete("/documents/{doc_id}", status_code=204)
def delete_document(doc_id: int, db: Session = Depends(get_db), user: User = Depends(require_role("admin"))):
    doc = db.get(Document, doc_id)
    if doc is None:
        raise NotFound("document")
    stored = Path(settings.upload_dir) / doc.stored_name
    db.delete(doc)  # chunks cascade; audit rows keep their chunk ids for the record
    db.commit()
    stored.unlink(missing_ok=True)
    bm25_index.invalidate()

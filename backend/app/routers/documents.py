"""Document library endpoints (ARCHITECTURE §6.3–6.8). Owner: Sunny.

S0: read endpoints work on whatever is in the DB; upload/patch/delete land in S2/S8.
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth import get_current_user, require_role
from app.db import get_db
from app.errors import ApiError, Forbidden, NotFound
from app.models import Chunk, Document, User
from app.schemas import ChunkList, ChunkOut, DocumentDetail, DocumentList, DocumentOut, FamilyOut, FamilyVersion, SectionInfo
from app.services.access import allowed_visibilities, can_view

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
        # Same 404 as a missing doc would leak existence; 403 is what the contract asks for.
        raise Forbidden()
    return doc


@router.post("/documents", status_code=201)
def upload_document(user: User = Depends(require_role("admin"))):
    raise ApiError(501, "NOT_IMPLEMENTED", "upload lands in S2")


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


@router.patch("/documents/{doc_id}")
def patch_document(doc_id: int, user: User = Depends(require_role("admin"))):
    raise ApiError(501, "NOT_IMPLEMENTED", "lands in S8")


@router.delete("/documents/{doc_id}", status_code=204)
def delete_document(doc_id: int, user: User = Depends(require_role("admin"))):
    raise ApiError(501, "NOT_IMPLEMENTED", "lands in S8")

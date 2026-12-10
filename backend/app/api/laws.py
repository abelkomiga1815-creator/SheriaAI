from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import exists, or_, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.constants import ROLE_ADMIN, STATUS_SUPERSEDED
from app.models.legal_document import LegalDocument
from app.models.legal_provision import LegalProvision
from app.models.legal_version import LegalVersion
from app.models.user import User
from app.schemas import DocumentDetailOut, DocumentOut, ProvisionBrief

router = APIRouter(prefix="/api/laws", tags=["laws"])


def _has_published():
    return exists().where(LegalVersion.document_id == LegalDocument.id, LegalVersion.is_published.is_(True))


@router.get("", response_model=list[DocumentOut])
def list_laws(
    status: str | None = None,
    document_type: str | None = None,
    jurisdiction: str | None = None,
    q: str | None = Query(default=None, max_length=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(LegalDocument).order_by(LegalDocument.year.desc(), LegalDocument.title)
    if user.role != ROLE_ADMIN:
        stmt = stmt.where(LegalDocument.is_active.is_(True), _has_published())
    if status:
        stmt = stmt.where(LegalDocument.status == status.upper())
    if document_type:
        stmt = stmt.where(LegalDocument.document_type == document_type.upper())
    if jurisdiction:
        stmt = stmt.where(LegalDocument.jurisdiction == jurisdiction.upper())
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(LegalDocument.title.ilike(like), LegalDocument.short_name.ilike(like)))
    return db.scalars(stmt.limit(200)).all()


def _visible_doc(db: Session, user: User, doc_id: int) -> LegalDocument:
    doc = db.get(LegalDocument, doc_id)
    if doc is None:
        raise HTTPException(404, "Document not found")
    if user.role != ROLE_ADMIN and (not doc.is_active or not any(v.is_published for v in doc.versions)):
        raise HTTPException(404, "Document not found")
    return doc


@router.get("/{doc_id}", response_model=DocumentDetailOut)
def law_detail(doc_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    doc = _visible_doc(db, user, doc_id)
    versions = doc.versions if user.role == ROLE_ADMIN else [v for v in doc.versions if v.is_published]
    data = DocumentOut.model_validate(doc).model_dump()
    data["versions"] = versions
    return data


@router.get("/{doc_id}/provisions", response_model=list[ProvisionBrief])
def law_provisions(
    doc_id: int,
    version_id: int | None = None,
    limit: int = Query(default=100, le=500),
    offset: int = 0,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = _visible_doc(db, user, doc_id)
    if version_id is None:
        pub = [v for v in doc.versions if v.is_published or user.role == ROLE_ADMIN]
        live = [v for v in pub if v.status != STATUS_SUPERSEDED] or pub
        if not live:
            return []
        version_id = live[-1].id
    version = db.get(LegalVersion, version_id)
    if version is None or version.document_id != doc.id or (not version.is_published and user.role != ROLE_ADMIN):
        raise HTTPException(404, "Version not found")
    rows = db.scalars(
        select(LegalProvision).where(LegalProvision.version_id == version_id).order_by(LegalProvision.ordinal).offset(offset).limit(limit)
    ).all()
    return [
        ProvisionBrief(id=p.id, label=p.label, heading=p.heading, part=p.part, chapter=p.chapter, page=p.page, preview=p.text[:200])
        for p in rows
    ]

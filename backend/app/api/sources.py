from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.constants import ROLE_ADMIN
from app.models.legal_document import LegalDocument
from app.models.legal_provision import LegalProvision
from app.models.legal_version import LegalVersion
from app.models.user import User

router = APIRouter(prefix="/api/sources", tags=["sources"])


@router.get("/{provision_id}")
def source_detail(provision_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    prov = db.get(LegalProvision, provision_id)
    if prov is None:
        raise HTTPException(404, "Source not found")
    version = db.get(LegalVersion, prov.version_id)
    doc = db.get(LegalDocument, prov.document_id)
    if user.role != ROLE_ADMIN and not (version.is_published and doc.is_active):
        raise HTTPException(404, "Source not found")

    def neighbour(order_desc: bool):
        q = select(LegalProvision.id).where(LegalProvision.version_id == prov.version_id)
        q = q.where(LegalProvision.ordinal < prov.ordinal).order_by(LegalProvision.ordinal.desc()) if order_desc else q.where(
            LegalProvision.ordinal > prov.ordinal
        ).order_by(LegalProvision.ordinal)
        return db.scalar(q.limit(1))

    return {
        "id": prov.id,
        "reference": prov.label,
        "heading": prov.heading,
        "part": prov.part,
        "chapter": prov.chapter,
        "page": prov.page,
        "text": prov.text,
        "document": {
            "id": doc.id,
            "title": doc.title,
            "year": doc.year,
            "status": doc.status,
            "type": doc.document_type,
            "jurisdiction": doc.jurisdiction,
            "language": doc.language,
            "source_authority": doc.source_authority,
            "source_url": doc.source_url,
        },
        "version": {
            "id": version.id,
            "label": version.version_label,
            "status": version.status,
            "effective_from": version.effective_from,
            "effective_to": version.effective_to,
        },
        "previous_id": neighbour(True),
        "next_id": neighbour(False),
    }

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import rate_limit_chat
from app.core.database import get_db
from app.models.constants import ROLE_ADMIN
from app.models.legal_document import LegalDocument
from app.models.user import User
from app.schemas import CompareIn
from app.services.comparison_service import ComparisonService
from app.services.rag_service import get_rag_service

router = APIRouter(prefix="/api/compare", tags=["compare"])


@router.get("/defaults")
def defaults(user: User = Depends(rate_limit_chat), db: Session = Depends(get_db)):
    a, b = ComparisonService.default_documents(db)
    brief = lambda d: None if d is None else {"id": d.id, "title": d.title, "year": d.year, "status": d.status}  # noqa: E731
    return {"document_a": brief(a), "document_b": brief(b)}


@router.post("")
def compare(body: CompareIn, user: User = Depends(rate_limit_chat), db: Session = Depends(get_db)):
    if body.document_a_id == body.document_b_id:
        raise HTTPException(422, "Choose two different documents")
    docs = []
    for doc_id in (body.document_a_id, body.document_b_id):
        d = db.get(LegalDocument, doc_id)
        if d is None or (user.role != ROLE_ADMIN and not d.is_active):
            raise HTTPException(404, f"Document {doc_id} not found")
        docs.append(d)
    result = ComparisonService(get_rag_service()).compare(db, body.topic, docs[0], docs[1], body.language)
    return {
        "topic": body.topic,
        "answer": result.answer,
        "sections": result.sections,
        "sources": result.sources,
        "sides": result.extra.get("sides"),
        "validation": result.validation,
        "insufficient_evidence": result.insufficient,
        "low_confidence": result.low_confidence,
    }

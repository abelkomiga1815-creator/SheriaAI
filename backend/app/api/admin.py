import hashlib
import re
from datetime import date
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.config import settings
from app.core.database import get_db
from app.ingestion.indexer import (
    missing_metadata,
    publish_version,
    reindex_provisions,
    run_job,
    set_document_status,
    sync_chunk_metadata,
    unpublish_version,
)
from app.models.admin import AuditLog, IngestionJob
from app.models.citation import Feedback
from app.models.constants import DOCUMENT_TYPES, STATUSES
from app.models.conversation import Message
from app.models.legal_document import LegalDocument
from app.models.legal_provision import LegalProvision
from app.models.legal_version import LegalVersion
from app.models.user import User
from app.schemas import (
    DocumentDetailOut,
    DocumentOut,
    DocumentPatch,
    JobOut,
    ProvisionPatch,
    ReindexIn,
    VersionPatch,
)
from app.services.audit import audit

router = APIRouter(prefix="/api/admin", tags=["admin"])


# ------------------------------------------------------------------ helpers
def _save_upload(file: UploadFile, doc_id: int) -> tuple[str, str]:
    ext = Path(file.filename or "").suffix.lower()
    if ext not in (".pdf", ".txt", ".md"):
        raise HTTPException(422, "Only PDF, TXT or MD files are accepted")
    limit = settings.max_upload_mb * 1024 * 1024
    dest_dir = Path(settings.storage_dir) / f"doc_{doc_id}"
    dest_dir.mkdir(parents=True, exist_ok=True)
    tmp = dest_dir / f"upload_{hashlib.md5(str(id(file)).encode()).hexdigest()[:8]}{ext}"
    h, size = hashlib.sha256(), 0
    with tmp.open("wb") as out:
        while chunk := file.file.read(1024 * 1024):
            size += len(chunk)
            if size > limit:
                out.close()
                tmp.unlink(missing_ok=True)
                raise HTTPException(413, f"File larger than {settings.max_upload_mb} MB")
            h.update(chunk)
            out.write(chunk)
    sha = h.hexdigest()
    final = dest_dir / f"{sha[:16]}{ext}"
    tmp.replace(final)
    return str(final), sha


def _new_job(db: Session, version: LegalVersion, user: User, job_type: str, publish: bool) -> IngestionJob:
    job = IngestionJob(
        document_id=version.document_id, version_id=version.id, job_type=job_type, status="pending", publish_when_done=publish, created_by=user.id
    )
    db.add(job)
    db.flush()
    return job


def _check_choice(value: str, allowed: tuple, name: str) -> str:
    v = value.upper()
    if v not in allowed:
        raise HTTPException(422, f"{name} must be one of: {', '.join(allowed)}")
    return v


# ------------------------------------------------------------------ documents
@router.post("/documents", response_model=JobOut, status_code=202)
def upload_document(
    background: BackgroundTasks,
    file: UploadFile = File(...),
    title: str = Form(...),
    year: int = Form(...),
    status: str = Form(...),
    document_type: str = Form(...),
    jurisdiction: str = Form("TANZANIA"),
    language: str = Form("EN"),
    domain: str | None = Form(None),
    source_authority: str | None = Form(None),
    source_url: str | None = Form(None),
    short_name: str | None = Form(None),
    description: str | None = Form(None),
    effective_from: date | None = Form(None),
    version_label: str = Form("v1"),
    publish: bool = Form(False),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    doc = LegalDocument(
        title=title.strip(),
        short_name=short_name,
        year=year,
        status=_check_choice(status, STATUSES, "status"),
        document_type=_check_choice(document_type, DOCUMENT_TYPES, "document_type"),
        jurisdiction=_check_choice(jurisdiction, ("TANZANIA", "ZANZIBAR"), "jurisdiction"),
        language=_check_choice(language, ("EN", "SW", "MIXED"), "language"),
        domain=domain,
        source_authority=source_authority,
        source_url=source_url,
        description=description,
        effective_from=effective_from,
        created_by=admin.id,
    )
    db.add(doc)
    db.flush()
    path, sha = _save_upload(file, doc.id)
    version = LegalVersion(
        document_id=doc.id,
        version_label=version_label,
        status=doc.status,
        effective_from=effective_from,
        file_path=path,
        file_sha256=sha,
        is_published=False,
    )
    db.add(version)
    db.flush()
    if publish:
        missing = missing_metadata(doc, version)
        if missing:
            db.rollback()
            raise HTTPException(422, f"Cannot publish without required metadata: {', '.join(missing)}")
    job = _new_job(db, version, admin, "ingest", publish)
    audit(db, admin.id, "upload_document", "legal_document", doc.id, {"title": doc.title, "sha256": sha})
    db.commit()
    background.add_task(run_job, job.id)
    return job


@router.get("/documents", response_model=list[DocumentDetailOut])
def admin_documents(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    docs = db.scalars(select(LegalDocument).order_by(LegalDocument.id.desc()).limit(500)).all()
    return [{**DocumentOut.model_validate(d).model_dump(), "versions": d.versions} for d in docs]


@router.patch("/documents/{doc_id}", response_model=DocumentOut)
def patch_document(doc_id: int, body: DocumentPatch, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    doc = db.get(LegalDocument, doc_id)
    if doc is None:
        raise HTTPException(404, "Document not found")
    data = body.model_dump(exclude_unset=True)
    if "document_type" in data and data["document_type"]:
        data["document_type"] = _check_choice(data["document_type"], DOCUMENT_TYPES, "document_type")
    new_status = data.pop("status", None)
    changes = {k: v for k, v in data.items() if getattr(doc, k) != v}
    for k, v in data.items():
        setattr(doc, k, v)
    if new_status and new_status != doc.status:
        set_document_status(db, doc, new_status, admin.id)
        changes["status"] = new_status
    db.flush()
    sync_chunk_metadata(db, doc.id)
    audit(db, admin.id, "edit_metadata", "legal_document", doc.id, {k: str(v) for k, v in changes.items()})
    db.commit()
    return doc


@router.post("/documents/{doc_id}/disable", response_model=DocumentOut)
def disable_document(doc_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return _toggle(db, admin, doc_id, False)


@router.post("/documents/{doc_id}/enable", response_model=DocumentOut)
def enable_document(doc_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return _toggle(db, admin, doc_id, True)


def _toggle(db: Session, admin: User, doc_id: int, active: bool) -> LegalDocument:
    doc = db.get(LegalDocument, doc_id)
    if doc is None:
        raise HTTPException(404, "Document not found")
    doc.is_active = active
    db.flush()
    sync_chunk_metadata(db, doc.id)
    audit(db, admin.id, "enable_document" if active else "disable_document", "legal_document", doc.id)
    db.commit()
    return doc


# ------------------------------------------------------------------ versions
@router.post("/documents/{doc_id}/versions", response_model=JobOut, status_code=202)
def add_version(
    doc_id: int,
    background: BackgroundTasks,
    file: UploadFile = File(...),
    version_label: str = Form(...),
    effective_from: date | None = Form(None),
    notes: str | None = Form(None),
    publish: bool = Form(False),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Add a new version. The old version stays intact; it is marked SUPERSEDED only when the new one is published."""
    doc = db.get(LegalDocument, doc_id)
    if doc is None:
        raise HTTPException(404, "Document not found")
    path, sha = _save_upload(file, doc.id)
    version = LegalVersion(
        document_id=doc.id, version_label=version_label, status=doc.status, effective_from=effective_from,
        file_path=path, file_sha256=sha, notes=notes, is_published=False,
    )
    db.add(version)
    db.flush()
    if publish:
        missing = missing_metadata(doc, version)
        if missing:
            db.rollback()
            raise HTTPException(422, f"Cannot publish without required metadata: {', '.join(missing)}")
    job = _new_job(db, version, admin, "ingest", publish)
    audit(db, admin.id, "add_version", "legal_version", version.id, {"document_id": doc.id, "label": version_label})
    db.commit()
    background.add_task(run_job, job.id)
    return job


@router.patch("/versions/{version_id}")
def patch_version(version_id: int, body: VersionPatch, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    v = db.get(LegalVersion, version_id)
    if v is None:
        raise HTTPException(404, "Version not found")
    data = body.model_dump(exclude_unset=True)
    for k, val in data.items():
        setattr(v, k, val)
    db.flush()
    sync_chunk_metadata(db, v.document_id)
    audit(db, admin.id, "edit_version", "legal_version", v.id, {k: str(x) for k, x in data.items()})
    db.commit()
    return {"ok": True}


@router.post("/versions/{version_id}/publish")
def publish(version_id: int, make_current: bool = True, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    try:
        v = publish_version(db, version_id, make_current=make_current, user_id=admin.id)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(422, str(exc))
    db.commit()
    return {"ok": True, "version_id": v.id, "status": v.status}


@router.post("/versions/{version_id}/unpublish")
def unpublish(version_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    try:
        unpublish_version(db, version_id, admin.id)
    except ValueError as exc:
        raise HTTPException(404, str(exc))
    db.commit()
    return {"ok": True}


@router.get("/versions/{version_id}/preview")
def preview(version_id: int, limit: int = Query(default=300, le=2000), admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Extracted Article/Section structure so an admin can verify parsing before publishing."""
    v = db.get(LegalVersion, version_id)
    if v is None:
        raise HTTPException(404, "Version not found")
    rows = db.scalars(select(LegalProvision).where(LegalProvision.version_id == version_id).order_by(LegalProvision.ordinal).limit(limit)).all()
    job = db.scalars(select(IngestionJob).where(IngestionJob.version_id == version_id).order_by(IngestionJob.id.desc())).first()
    return {
        "version": {"id": v.id, "label": v.version_label, "status": v.status, "is_published": v.is_published},
        "last_job": JobOut.model_validate(job) if job else None,
        "provisions": [
            {"id": p.id, "reference": p.label, "kind": p.kind, "heading": p.heading, "part": p.part, "chapter": p.chapter, "page": p.page, "chars": len(p.text), "text_preview": p.text[:400]}
            for p in rows
        ],
    }


@router.patch("/provisions/{provision_id}")
def patch_provision(provision_id: int, body: ProvisionPatch, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Correct extracted text; only this provision's chunks are re-embedded."""
    p = db.get(LegalProvision, provision_id)
    if p is None:
        raise HTTPException(404, "Provision not found")
    before = len(p.text)
    p.text = body.text
    if body.heading is not None:
        p.heading = body.heading
    db.flush()
    reindex_provisions(db, p.version_id, [p.id])
    audit(db, admin.id, "edit_provision", "legal_provision", p.id, {"chars_before": before, "chars_after": len(body.text)})
    db.commit()
    return {"ok": True}


# ------------------------------------------------------------------ reindex + jobs
@router.post("/reindex", response_model=list[JobOut], status_code=202)
def reindex(body: ReindexIn, background: BackgroundTasks, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    version_ids = set(body.version_ids)
    if body.document_ids:
        version_ids |= set(db.scalars(select(LegalVersion.id).where(LegalVersion.document_id.in_(body.document_ids))))
    if not version_ids:
        raise HTTPException(422, "Provide document_ids or version_ids")
    jobs = []
    for vid in sorted(version_ids):
        v = db.get(LegalVersion, vid)
        if v is None:
            continue
        jobs.append(_new_job(db, v, admin, "reindex", False))
    audit(db, admin.id, "reindex", "legal_version", None, {"version_ids": sorted(version_ids)})
    db.commit()
    for j in jobs:
        background.add_task(run_job, j.id)
    return jobs


@router.get("/ingestion-jobs", response_model=list[JobOut])
def jobs(limit: int = Query(default=50, le=200), admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return db.scalars(select(IngestionJob).order_by(IngestionJob.id.desc()).limit(limit)).all()


@router.get("/ingestion-jobs/{job_id}", response_model=JobOut)
def job_detail(job_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    j = db.get(IngestionJob, job_id)
    if j is None:
        raise HTTPException(404, "Job not found")
    return j


# ------------------------------------------------------------------ review + audit
@router.get("/review/messages")
def review_messages(limit: int = Query(default=100, le=300), admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Low-confidence answers and answers that received negative feedback."""
    neg = select(Feedback.message_id).where(Feedback.rating < 0)
    msgs = db.scalars(
        select(Message)
        .where(Message.role == "assistant", (Message.low_confidence.is_(True)) | (Message.id.in_(neg)))
        .order_by(Message.id.desc())
        .limit(limit)
    ).all()
    out = []
    for m in msgs:
        q = db.scalars(
            select(Message).where(Message.conversation_id == m.conversation_id, Message.id < m.id, Message.role == "user").order_by(Message.id.desc())
        ).first()
        fb = db.scalars(select(Feedback).where(Feedback.message_id == m.id)).all()
        out.append(
            {
                "message_id": m.id,
                "conversation_id": m.conversation_id,
                "question": q.content if q else None,
                "answer": m.content[:1500],
                "mode": m.mode,
                "low_confidence": m.low_confidence,
                "validation": (m.meta or {}).get("validation"),
                "source_provision_ids": (m.meta or {}).get("source_provision_ids"),
                "feedback": [{"rating": f.rating, "comment": f.comment} for f in fb],
                "created_at": m.created_at,
            }
        )
    return out


@router.get("/audit-logs")
def audit_logs(limit: int = Query(default=100, le=500), admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    rows = db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)).all()
    return [
        {"id": r.id, "user_id": r.user_id, "action": r.action, "entity_type": r.entity_type, "entity_id": r.entity_id, "details": r.details, "created_at": r.created_at}
        for r in rows
    ]

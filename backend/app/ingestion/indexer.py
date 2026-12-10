"""Indexing: provisions -> chunks -> embeddings -> pgvector, plus publish/version lifecycle (spec section 16)."""
import logging
from datetime import date, datetime, timezone

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal
from app.ingestion.document_chunker import chunk_provision, split_into_provisions
from app.ingestion.embedding import get_embedding_service
from app.ingestion.pdf_parser import IngestionError, parse_file
from app.models.admin import IngestionJob
from app.models.constants import (
    JOB_COMPLETED,
    JOB_FAILED,
    JOB_RUNNING,
    REQUIRED_METADATA,
    STATUS_CURRENT,
    STATUS_PROPOSED,
    STATUS_REPEALED,
    STATUS_SUPERSEDED,
)
from app.models.legal_document import LegalDocument
from app.models.legal_provision import DocumentChunk, LegalProvision
from app.models.legal_version import LegalVersion
from app.services.audit import audit

log = logging.getLogger(__name__)


# ---------------------------------------------------------------- metadata rules
def missing_metadata(doc: LegalDocument, version: LegalVersion) -> list[str]:
    missing = [f for f in REQUIRED_METADATA if not getattr(doc, f if f != "document_type" else "document_type", None)]
    if not (version.version_label or "").strip():
        missing.append("version_label")
    return missing


# ---------------------------------------------------------------- chunk metadata sync
def sync_chunk_metadata(db: Session, document_id: int) -> None:
    """Copy document/version metadata onto the denormalised chunk columns used for filtering."""
    doc = db.get(LegalDocument, document_id)
    if doc is None:
        return
    versions = db.scalars(select(LegalVersion).where(LegalVersion.document_id == document_id)).all()
    for v in versions:
        db.execute(
            update(DocumentChunk)
            .where(DocumentChunk.version_id == v.id)
            .values(
                status=v.status,
                document_type=doc.document_type,
                jurisdiction=doc.jurisdiction,
                year=doc.year,
                language=doc.language,
                domain=doc.domain,
                effective_from=v.effective_from or doc.effective_from,
                effective_to=v.effective_to,
                is_published=bool(v.is_published and doc.is_active),
            )
        )


# ---------------------------------------------------------------- chunk building
def _embedding_text(doc: LegalDocument, prov: LegalProvision, chunk: str) -> str:
    head = f"{doc.title} ({doc.year}) - {prov.label}"
    if prov.heading:
        head += f" - {prov.heading}"
    return f"{head}\n{chunk}"


def _rebuild_chunks(db: Session, doc: LegalDocument, version: LegalVersion, provisions: list[LegalProvision]) -> int:
    texts: list[str] = []
    owners: list[tuple[LegalProvision, int, str]] = []
    for p in provisions:
        pieces = chunk_provision(p.text, settings.chunk_max_chars, settings.chunk_overlap_chars)
        for i, piece in enumerate(pieces):
            texts.append(_embedding_text(doc, p, piece))
            owners.append((p, i, piece))
    vectors = get_embedding_service().embed_documents(texts)
    published = bool(version.is_published and doc.is_active)
    for (p, i, piece), vec in zip(owners, vectors):
        db.add(
            DocumentChunk(
                provision_id=p.id,
                document_id=doc.id,
                version_id=version.id,
                chunk_index=i,
                chunk_text=piece,
                embedding=vec,
                meta={
                    "title": doc.title,
                    "label": p.label,
                    "heading": p.heading,
                    "part": p.part,
                    "chapter": p.chapter,
                    "page": p.page,
                },
                status=version.status,
                document_type=doc.document_type,
                jurisdiction=doc.jurisdiction,
                year=doc.year,
                language=doc.language,
                domain=doc.domain,
                effective_from=version.effective_from or doc.effective_from,
                effective_to=version.effective_to,
                is_published=published,
            )
        )
    db.flush()
    return len(owners)


# ---------------------------------------------------------------- ingestion
def ingest_version(db: Session, version_id: int) -> dict:
    version = db.get(LegalVersion, version_id)
    if version is None:
        raise IngestionError(f"Version {version_id} not found")
    doc = db.get(LegalDocument, version.document_id)
    if not version.file_path:
        raise IngestionError("This version has no uploaded file")

    pages = parse_file(version.file_path)
    parsed = split_into_provisions(pages, doc.document_type)
    if not parsed:
        raise IngestionError("No provisions could be extracted from the document")

    db.execute(delete(LegalProvision).where(LegalProvision.version_id == version.id))  # chunks cascade
    db.flush()

    rows: list[LegalProvision] = []
    for p in parsed:
        row = LegalProvision(
            document_id=doc.id,
            version_id=version.id,
            ordinal=p.ordinal,
            kind=p.kind,
            part=p.part,
            chapter=p.chapter,
            article=p.number if p.kind == "ARTICLE" else None,
            section=p.number if p.kind == "SECTION" else None,
            heading=p.heading,
            text=p.text,
            page=p.page_start,
        )
        db.add(row)
        rows.append(row)
    db.flush()

    chunk_count = _rebuild_chunks(db, doc, version, rows)
    numbered = sum(1 for r in rows if r.article or r.section)
    stats = {
        "pages": len(pages),
        "provisions": len(rows),
        "numbered_provisions": numbered,
        "chunks": chunk_count,
        "avg_provision_chars": int(sum(len(r.text) for r in rows) / max(len(rows), 1)),
        "structure_warning": numbered < 3,
    }
    stats["quality_ok"] = chunk_count > 0 and not stats["structure_warning"]
    return stats


def reindex_provisions(db: Session, version_id: int, provision_ids: list[int] | None = None) -> dict:
    """Re-chunk and re-embed existing provisions (after a text correction or an embedding-model change)."""
    version = db.get(LegalVersion, version_id)
    if version is None:
        raise IngestionError(f"Version {version_id} not found")
    doc = db.get(LegalDocument, version.document_id)
    q = select(LegalProvision).where(LegalProvision.version_id == version_id).order_by(LegalProvision.ordinal)
    if provision_ids:
        q = q.where(LegalProvision.id.in_(provision_ids))
    provisions = db.scalars(q).all()
    if not provisions:
        raise IngestionError("No provisions to reindex")
    db.execute(delete(DocumentChunk).where(DocumentChunk.provision_id.in_([p.id for p in provisions])))
    db.flush()
    n = _rebuild_chunks(db, doc, version, list(provisions))
    return {"provisions": len(provisions), "chunks": n, "quality_ok": n > 0}


# ---------------------------------------------------------------- publish lifecycle
def publish_version(db: Session, version_id: int, make_current: bool = True, user_id: int | None = None) -> LegalVersion:
    version = db.get(LegalVersion, version_id)
    if version is None:
        raise ValueError("Version not found")
    doc = db.get(LegalDocument, version.document_id)
    missing = missing_metadata(doc, version)
    if missing:
        raise ValueError(f"Cannot publish: missing required metadata: {', '.join(missing)}")
    chunks = db.scalar(select(func.count()).select_from(DocumentChunk).where(DocumentChunk.version_id == version_id))
    if not chunks:
        raise ValueError("Cannot publish: version has no indexed chunks. Run ingestion first.")

    if make_current and doc.status in (STATUS_CURRENT, STATUS_PROPOSED):
        olds = db.scalars(
            select(LegalVersion).where(
                LegalVersion.document_id == doc.id,
                LegalVersion.id != version.id,
                LegalVersion.is_published.is_(True),
                LegalVersion.status == doc.status,
            )
        ).all()
        for old in olds:
            old.status = STATUS_SUPERSEDED
            if old.effective_to is None:
                old.effective_to = version.effective_from or date.today()
        version.status = doc.status
    elif version.status not in (STATUS_SUPERSEDED, STATUS_REPEALED):
        version.status = doc.status
    version.is_published = True
    db.flush()
    sync_chunk_metadata(db, doc.id)
    audit(db, user_id, "publish_version", "legal_version", version.id, {"document_id": doc.id, "label": version.version_label})
    return version


def unpublish_version(db: Session, version_id: int, user_id: int | None = None) -> LegalVersion:
    version = db.get(LegalVersion, version_id)
    if version is None:
        raise ValueError("Version not found")
    version.is_published = False
    db.flush()
    sync_chunk_metadata(db, version.document_id)
    audit(db, user_id, "unpublish_version", "legal_version", version.id, {"document_id": version.document_id})
    return version


def set_document_status(db: Session, doc: LegalDocument, new_status: str, user_id: int | None = None) -> None:
    old = doc.status
    doc.status = new_status
    for v in doc.versions:
        if v.status not in (STATUS_SUPERSEDED, STATUS_REPEALED) or new_status == STATUS_REPEALED:
            v.status = new_status
    db.flush()
    sync_chunk_metadata(db, doc.id)
    audit(db, user_id, "set_status", "legal_document", doc.id, {"from": old, "to": new_status})


# ---------------------------------------------------------------- background jobs
def run_job(job_id: int) -> None:
    """Executed as a FastAPI background task or by scripts. Uses its own DB session."""
    db = SessionLocal()
    try:
        job = db.get(IngestionJob, job_id)
        if job is None:
            return
        job.status = JOB_RUNNING
        db.commit()
        try:
            if job.job_type == "reindex":
                stats = reindex_provisions(db, job.version_id)
            else:
                stats = ingest_version(db, job.version_id)
            if job.publish_when_done:
                if stats.get("quality_ok"):
                    publish_version(db, job.version_id, make_current=True, user_id=job.created_by)
                    stats["published"] = True
                else:
                    stats["published"] = False
                    stats["publish_skipped_reason"] = "quality check failed; review the preview and publish manually"
            job.status = JOB_COMPLETED
            job.stats = stats
            job.error = None
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            job = db.get(IngestionJob, job_id)
            job.status = JOB_FAILED
            job.error = str(exc)[:2000]
            log.exception("ingestion job %s failed", job_id)
        job.finished_at = datetime.now(timezone.utc)
        db.commit()
    finally:
        db.close()

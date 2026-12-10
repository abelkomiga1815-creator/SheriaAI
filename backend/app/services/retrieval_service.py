"""Hybrid retrieval: metadata filter -> keyword (FTS) + vector search -> rerank (spec section 6)."""
import re
from dataclasses import dataclass, field
from datetime import date

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.ingestion.embedding import get_embedding_service
from app.models.legal_document import LegalDocument
from app.models.legal_provision import DocumentChunk, LegalProvision, make_label
from app.models.legal_version import LegalVersion
from app.services.question_processor import keywords_from, tokenize
from app.services.types import RetrievedChunk, RoutedQuestion


@dataclass
class RetrievalFilters:
    statuses: list[str] | None = None
    document_types: list[str] | None = None
    jurisdictions: list[str] | None = None
    years: list[int] | None = None
    document_ids: list[int] | None = None
    version_ids: list[int] | None = None
    domain: str | None = None  # soft boost only
    extra: dict = field(default_factory=dict)

    @classmethod
    def from_routed(cls, r: RoutedQuestion) -> "RetrievalFilters":
        return cls(
            statuses=r.statuses,
            document_types=r.document_types,
            jurisdictions=r.jurisdictions,
            years=r.years,
            domain=r.domain,
        )


def _conditions(f: RetrievalFilters) -> list:
    today = date.today()
    conds = [DocumentChunk.is_published.is_(True)]
    if f.statuses:
        conds.append(DocumentChunk.status.in_(f.statuses))
    if f.document_types:
        conds.append(DocumentChunk.document_type.in_(f.document_types))
    if f.jurisdictions:
        conds.append(DocumentChunk.jurisdiction.in_(f.jurisdictions))
    if f.years:
        conds.append(DocumentChunk.year.in_(f.years))
    if f.document_ids:
        conds.append(DocumentChunk.document_id.in_(f.document_ids))
    if f.version_ids:
        conds.append(DocumentChunk.version_id.in_(f.version_ids))
    # A CURRENT version must be inside its effective-date window (never use an expired source as current).
    conds.append(
        or_(
            DocumentChunk.status != "CURRENT",
            and_(
                or_(DocumentChunk.effective_from.is_(None), DocumentChunk.effective_from <= today),
                or_(DocumentChunk.effective_to.is_(None), DocumentChunk.effective_to >= today),
            ),
        )
    )
    return conds


def build_tsquery(keywords: list[str]) -> str | None:
    toks = [re.sub(r"[^\w]", "", k, flags=re.UNICODE) for k in keywords]
    toks = [t for t in toks if len(t) >= 3]
    return " | ".join(dict.fromkeys(toks)) if toks else None


def _sim_floor(sim: float) -> float:
    floor = settings.similarity_floor
    return max(0.0, min(1.0, (sim - floor) / (1.0 - floor))) if floor < 1.0 else 0.0


def _overlap(query_tokens: set[str], text: str) -> float:
    if not query_tokens:
        return 0.0
    toks = set(tokenize(text))
    return len(query_tokens & toks) / len(query_tokens)


class RetrievalService:
    def retrieve(
        self,
        db: Session,
        query: str,
        filters: RetrievalFilters,
        article_refs: list[tuple[str, str]] | None = None,
        top_k: int | None = None,
        apply_threshold: bool = True,
    ) -> list[RetrievedChunk]:
        top_k = top_k or settings.retrieval_top_k
        cand_k = settings.retrieval_candidate_k
        conds = _conditions(filters)
        kws = keywords_from(query)
        qvec = get_embedding_service().embed_query(query)

        dist = DocumentChunk.embedding.cosine_distance(qvec)
        base_cols = (DocumentChunk, (1 - dist).label("sim"))

        found: dict[int, tuple[DocumentChunk, float, bool]] = {}

        # 1) vector candidates
        rows = db.execute(select(*base_cols).where(*conds).order_by(dist).limit(cand_k)).all()
        for chunk, sim in rows:
            found[chunk.id] = (chunk, float(sim), False)

        # 2) keyword candidates (Postgres full-text, 'simple' config: no Swahili stemmer exists)
        tsq_text = build_tsquery(kws)
        if tsq_text:
            tsq = func.to_tsquery("simple", tsq_text)
            rank = func.ts_rank_cd(DocumentChunk.tsv, tsq)
            rows = db.execute(
                select(*base_cols).where(*conds, DocumentChunk.tsv.op("@@")(tsq)).order_by(rank.desc()).limit(cand_k)
            ).all()
            for chunk, sim in rows:
                found.setdefault(chunk.id, (chunk, float(sim), False))

        # 3) exact Article / Section references ("Ibara ya 64", "Section 41")
        for kind, num in article_refs or []:
            rows = db.execute(
                select(*base_cols)
                .join(LegalProvision, LegalProvision.id == DocumentChunk.provision_id)
                .where(*conds, or_(LegalProvision.article == num, LegalProvision.section == num))
                .order_by(DocumentChunk.chunk_index)
                .limit(6)
            ).all()
            for chunk, sim in rows:
                found[chunk.id] = (chunk, float(sim), True)

        if not found:
            return []

        # ---- rerank -----------------------------------------------------
        qtokens = set(kws)
        scored: list[tuple[float, DocumentChunk, float, float, bool]] = []
        for chunk, sim, exact in found.values():
            lex = _overlap(qtokens, f"{(chunk.meta or {}).get('heading') or ''} {chunk.chunk_text}")
            score = 0.55 * _sim_floor(sim) + 0.35 * lex
            if exact:
                score += 0.35
            if filters.domain and chunk.domain and chunk.domain == filters.domain:
                score += 0.05
            scored.append((min(score, 1.0), chunk, sim, lex, exact))
        scored.sort(key=lambda t: t[0], reverse=True)

        selected: list[tuple[float, DocumentChunk, float, float, bool]] = []
        per_prov: dict[int, int] = {}
        for item in scored:
            score, chunk, _, _, exact = item
            if apply_threshold and not exact and score < settings.min_relevance:
                continue
            if per_prov.get(chunk.provision_id, 0) >= settings.max_chunks_per_provision:
                continue
            per_prov[chunk.provision_id] = per_prov.get(chunk.provision_id, 0) + 1
            selected.append(item)
            if len(selected) >= top_k:
                break

        return self._hydrate(db, selected)

    def _hydrate(self, db: Session, selected) -> list[RetrievedChunk]:
        if not selected:
            return []
        prov_ids = {c.provision_id for _, c, *_ in selected}
        provs = {p.id: p for p in db.scalars(select(LegalProvision).where(LegalProvision.id.in_(prov_ids)))}
        doc_ids = {c.document_id for _, c, *_ in selected}
        docs = {d.id: d for d in db.scalars(select(LegalDocument).where(LegalDocument.id.in_(doc_ids)))}
        ver_ids = {c.version_id for _, c, *_ in selected}
        vers = {v.id: v for v in db.scalars(select(LegalVersion).where(LegalVersion.id.in_(ver_ids)))}

        out: list[RetrievedChunk] = []
        for score, chunk, sim, lex, exact in selected:
            p, d, v = provs[chunk.provision_id], docs[chunk.document_id], vers[chunk.version_id]
            out.append(
                RetrievedChunk(
                    chunk_id=chunk.id,
                    provision_id=p.id,
                    document_id=d.id,
                    version_id=v.id,
                    document_title=d.title,
                    year=d.year,
                    status=chunk.status,
                    document_type=chunk.document_type,
                    jurisdiction=chunk.jurisdiction,
                    label=make_label(p.kind, p.article, p.section, p.page, p.heading),
                    text=chunk.chunk_text,
                    page=p.page,
                    heading=p.heading,
                    version_label=v.version_label,
                    source_authority=d.source_authority,
                    source_url=d.source_url,
                    effective_from=chunk.effective_from,
                    effective_to=chunk.effective_to,
                    vector_score=round(sim, 4),
                    keyword_score=round(lex, 4),
                    exact_match=exact,
                    score=round(score, 4),
                )
            )
        return out


_retrieval = RetrievalService()


def get_retrieval_service() -> RetrievalService:
    return _retrieval

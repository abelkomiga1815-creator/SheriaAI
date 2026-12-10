"""Comparison engine, e.g. Constitution 1977 (CURRENT) vs Proposed Constitution 2014 (PROPOSED) (spec section 9).

Each side is retrieved separately from its own document/version, so the two are never mixed.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.constants import STATUS_SUPERSEDED, TYPE_CONSTITUTION
from app.models.legal_document import LegalDocument
from app.models.legal_version import LegalVersion
from app.services.citation_service import source_payload
from app.services.question_processor import keywords_from
from app.services.rag_service import AnswerResult, RagService, render_system
from app.services.retrieval_service import RetrievalFilters
from app.services.types import RoutedQuestion

SIDE_TOP_K = 5

TABLE_COLUMNS = {
    "sw": "Kipengele | {a} | {b} | Tofauti ya maandiko | Status | Chanzo",
    "en": "Topic | {a} | {b} | Difference in the texts | Status | Source",
}


class ComparisonService:
    def __init__(self, rag: RagService) -> None:
        self.rag = rag
        self.retrieval = rag.retrieval

    # ---- document selection --------------------------------------
    @staticmethod
    def default_documents(db: Session) -> tuple[LegalDocument | None, LegalDocument | None]:
        base = select(LegalDocument).where(
            LegalDocument.document_type == TYPE_CONSTITUTION,
            LegalDocument.is_active.is_(True),
            LegalDocument.jurisdiction == "TANZANIA",
        )
        a = db.scalars(base.where(LegalDocument.year == 1977, LegalDocument.status == "CURRENT")).first()
        b = db.scalars(base.where(LegalDocument.year == 2014, LegalDocument.status.in_(["PROPOSED", "HISTORICAL"]))).first()
        return a, b

    @staticmethod
    def active_version_ids(db: Session, doc: LegalDocument) -> list[int]:
        vs = db.scalars(
            select(LegalVersion)
            .where(LegalVersion.document_id == doc.id, LegalVersion.is_published.is_(True))
            .order_by(LegalVersion.id.desc())
        ).all()
        live = [v.id for v in vs if v.status != STATUS_SUPERSEDED]
        return live[:1] or [v.id for v in vs[:1]]

    # ---- entry points ----------------------------------------------
    def answer_question(self, db: Session, routed: RoutedQuestion, lang: str, history: list[dict] | None) -> AnswerResult:
        a, b = self.default_documents(db)
        if a is None or b is None:
            res = self.rag.insufficient(routed, lang)
            missing = "Katiba ya 1977" if a is None else "Katiba Inayopendekezwa ya 2014"
            if lang == "en":
                missing = "the 1977 Constitution" if a is None else "the 2014 Proposed Constitution"
                res.answer = f"The comparison needs {missing}, which is not published in the knowledge base yet. Ask an administrator to ingest it."
            else:
                res.answer = f"Ulinganisho unahitaji {missing}, ambayo bado haijawekwa kwenye kanzidata. Mwombe msimamizi aiweke."
            res.sections = {"answer": res.answer}
            return res
        return self._run(db, routed, a, b, routed.normalized, lang, history)

    def compare(self, db: Session, topic: str, doc_a: LegalDocument, doc_b: LegalDocument, lang: str) -> AnswerResult:
        routed = RoutedQuestion(
            original=topic,
            normalized=topic,
            language=lang,
            domain="constitutional",
            mode="comparison",
            keywords=keywords_from(topic),
        )
        return self._run(db, routed, doc_a, doc_b, topic, lang, None)

    # ---- core -------------------------------------------------------
    def _run(self, db: Session, routed: RoutedQuestion, a: LegalDocument, b: LegalDocument, query: str, lang: str, history) -> AnswerResult:
        side_chunks = {}
        for side, doc in (("A", a), ("B", b)):
            f = RetrievalFilters(document_ids=[doc.id], version_ids=self.active_version_ids(db, doc))
            chunks = self.retrieval.retrieve(db, query, f, None, top_k=SIDE_TOP_K)
            for c in chunks:
                c.side = side
            side_chunks[side] = chunks

        all_chunks = side_chunks["A"] + side_chunks["B"]
        if not all_chunks:
            return self.rag.insufficient(routed, lang)

        notes = []
        for side in ("A", "B"):
            if not side_chunks[side]:
                notes.append(f"No relevant provision was retrieved for SIDE {side}; state this instead of guessing.")
        label_a = f"{a.title} ({a.year}, {a.status})"
        label_b = f"{b.title} ({b.year}, {b.status})"
        notes.append(f"SIDE A = {label_a}. SIDE B = {label_b}.")

        extra = {
            "sides": {
                "A": {
                    "document": {"id": a.id, "title": a.title, "year": a.year, "status": a.status},
                    "provisions": [source_payload(i, c) for i, c in enumerate(side_chunks["A"], start=1)],
                },
                "B": {
                    "document": {"id": b.id, "title": b.title, "year": b.year, "status": b.status},
                    "provisions": [source_payload(i + len(side_chunks["A"]), c) for i, c in enumerate(side_chunks["B"], start=1)],
                },
            }
        }
        cols = TABLE_COLUMNS[lang].format(a=f"{a.short_name or a.title} {a.year} ({a.status})", b=f"{b.short_name or b.title} {b.year} ({b.status})")
        system = render_system("comparison", lang, table_columns=cols)
        return self.rag.generate_validated(routed, all_chunks, system, lang, history, " ".join(notes), extra)

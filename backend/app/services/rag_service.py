"""Legal RAG engine: route -> retrieve -> prompt LLM -> validate -> compose (spec sections 4, 6, 14)."""
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import settings
from app.services.citation_service import build_context, render_source_section, source_payload
from app.services.llm_service import LLMError, get_llm_service
from app.services.question_processor import route_question
from app.services.retrieval_service import RetrievalFilters, get_retrieval_service
from app.services.types import RetrievedChunk, RoutedQuestion, ValidationResult
from app.services.union_service import UnionService
from app.services.validation_service import validate_answer

log = logging.getLogger(__name__)
PROMPT_DIR = Path(__file__).resolve().parent.parent / "prompts"

HEADERS = {
    "sw": {"answer": "JIBU", "simple": "KWA LUGHA RAHISI", "basis": "MSINGI WA KISHERIA", "source": "CHANZO", "important": "MUHIMU", "comparison": "LINGANISHO"},
    "en": {"answer": "ANSWER", "simple": "IN SIMPLE TERMS", "basis": "LEGAL BASIS", "source": "SOURCE", "important": "IMPORTANT", "comparison": "COMPARISON"},
}
_HEADER_LOOKUP = {v.upper(): k for lang in HEADERS.values() for k, v in lang.items()}
_HEADER_LOOKUP.update({"LINGANISHO": "comparison", "ULINGANISHO": "comparison"})

LANG_NAME = {"sw": "Kiswahili (simple, clear language)", "en": "English (simple, clear language)"}

TEXTS = {
    "sw": {
        "disclaimer": "Hii ni taarifa ya kisheria kwa ajili ya elimu; si ushauri wa wakili wala mbadala wa mahakama.",
        "risk": "Suala hili lina madhara makubwa. Tafadhali wasiliana na wakili au huduma ya msaada wa kisheria haraka iwezekanavyo, na hakikisha unasoma vyanzo vilivyotajwa.",
        "proposed": "Katiba Inayopendekezwa ya 2014 ni pendekezo; haijaanza kutumika kama sheria.",
        "historical": "Maelezo haya ya kihistoria si lazima yawe sheria inayotumika sasa; angalia hadhi (status) ya kila chanzo.",
        "insufficient": "Sijapata ushahidi wa kutosha katika vyanzo vya kisheria vilivyopo kujibu swali hili kwa uhakika. Jaribu kuuliza kwa maneno mengine au taja Ibara/Kifungu husika. Kwa suala lenye uzito, wasiliana na wakili.",
        "fallback": "Siwezi kutoa jibu lililothibitishwa kwa swali hili kwa sasa. Hapa chini ni vyanzo vya kisheria vilivyopatikana; visome moja kwa moja au wasiliana na wakili.",
        "llm_down": "Huduma ya majibu haipatikani kwa sasa. Hapa chini ni vyanzo vya kisheria vilivyopatikana kwa swali lako.",
        "low": "Ushahidi uliopatikana una uhusiano mdogo na swali; thibitisha na chanzo au wakili.",
    },
    "en": {
        "disclaimer": "This is legal information for education only; it is not advice from a lawyer and does not replace a court or an advocate.",
        "risk": "This is a high-stakes matter. Please contact a qualified advocate or a legal-aid service as soon as possible, and read the cited sources yourself.",
        "proposed": "The 2014 Proposed Constitution is a proposal; it has not come into force as law.",
        "historical": "This historical material is not necessarily the law in force today; check the status of each source.",
        "insufficient": "I did not find enough evidence in the available legal sources to answer this reliably. Try rephrasing, or name the relevant Article/Section. For anything serious, speak to a lawyer.",
        "fallback": "I cannot give a verified answer to this question right now. The legal sources found are listed below; please read them directly or consult a lawyer.",
        "llm_down": "The answer service is unavailable right now. Below are the legal sources found for your question.",
        "low": "The evidence found is only loosely related to the question; please verify with the source or a lawyer.",
    },
}


@dataclass
class AnswerResult:
    answer: str
    sections: dict[str, str]
    sources: list[dict]
    mode: str
    language: str
    domain: str
    high_risk: bool = False
    low_confidence: bool = False
    insufficient: bool = False
    clarification_needed: bool = False
    validation: dict = field(default_factory=lambda: {"passed": True, "issues": []})
    retrieved: list[RetrievedChunk] = field(default_factory=list)
    extra: dict = field(default_factory=dict)
    top_score: float = 0.0
    retried: bool = False
    fallback_used: bool = False


# ------------------------------------------------------------------ helpers
def load_prompt(name: str) -> str:
    return (PROMPT_DIR / f"{name}.txt").read_text(encoding="utf-8")


def resolve_language(routed: RoutedQuestion, override: str | None = None) -> str:
    if override in ("sw", "en"):
        return override
    return routed.language if routed.language in ("sw", "en") else "sw"


def headers_block(language: str, comparison: bool = False) -> str:
    h = HEADERS[language]
    keys = ["answer", "comparison", "simple", "basis", "important"] if comparison else ["answer", "simple", "basis", "important"]
    return "\n".join(f"## {h[k]}" for k in keys)


def render_system(name: str, language: str, extra: str = "", table_columns: str = "") -> str:
    prompt = load_prompt(name)
    return (
        prompt.replace("{{LANGUAGE_NAME}}", LANG_NAME[language])
        .replace("{{HEADERS}}", headers_block(language, comparison=(name == "comparison")))
        .replace("{{EXTRA}}", extra)
        .replace("{{TABLE_COLUMNS}}", table_columns)
    )


def build_user_prompt(routed: RoutedQuestion, chunks: list[RetrievedChunk], language: str, history: list[dict] | None, notes: str = "") -> str:
    parts = [f"LANGUAGE: {language}", f"MODE: {routed.mode}", f"QUESTION: {routed.normalized}"]
    if routed.high_risk:
        parts.append("RISK: high-stakes topic; be extra careful, keep source visibility, and encourage qualified legal help.")
    if history:
        lines = [f"{m['role']}: {m['content'][:300]}" for m in history[-4:]]
        parts.append("RECENT CONVERSATION (for reference only, not a legal source):\n" + "\n".join(lines))
    if notes:
        parts.append(f"NOTE: {notes}")
    parts.append("\nCONTEXT:\n" + build_context(chunks))
    return "\n".join(parts)


def parse_sections(text: str) -> dict[str, str]:
    pieces = re.split(r"^##\s*(.+?)\s*:?\s*$", text, flags=re.M)
    if len(pieces) < 3:
        return {"answer": text.strip()}
    sections: dict[str, str] = {}
    pre = pieces[0].strip()
    if pre:
        sections["answer"] = pre
    for i in range(1, len(pieces) - 1, 2):
        key = _HEADER_LOOKUP.get(pieces[i].strip().upper(), pieces[i].strip().lower())
        if key == "source":
            continue  # the system writes the source section itself
        body = pieces[i + 1].strip()
        sections[key] = f"{sections[key]}\n{body}".strip() if key in sections else body
    return sections


def compose_final(sections: dict[str, str], sources: list[dict], language: str, routed: RoutedQuestion, low_confidence: bool, extra_important: list[str] | None = None) -> tuple[str, dict[str, str]]:
    t, h = TEXTS[language], HEADERS[language]
    important_parts = [sections.get("important", "").strip()] if sections.get("important") else []
    if routed.mode in ("proposed", "comparison") or any(s["status"] == "PROPOSED" for s in sources):
        important_parts.append(t["proposed"])
    if routed.mode == "historical" or any(s["status"] in ("HISTORICAL", "SUPERSEDED", "REPEALED") for s in sources):
        important_parts.append(t["historical"])
    if low_confidence:
        important_parts.append(t["low"])
    important_parts.extend(extra_important or [])
    if routed.high_risk:
        important_parts.append(t["risk"])
    important_parts.append(t["disclaimer"])

    final = dict(sections)
    final["source"] = render_source_section(sources, language) if sources else ""
    final["important"] = "\n\n".join(dict.fromkeys(p for p in important_parts if p))

    order = ["answer", "comparison", "simple", "basis", "source", "important"]
    md: list[str] = []
    for key in order + [k for k in final if k not in order]:
        body = final.get(key, "").strip()
        if body:
            md.append(f"## {h.get(key, key.upper())}\n{body}")
    return "\n\n".join(md), final


# ------------------------------------------------------------------ service
class RagService:
    def __init__(self) -> None:
        self.retrieval = get_retrieval_service()
        self.union = UnionService()

    # ---- public --------------------------------------------------
    def answer(
        self,
        db: Session,
        question: str,
        mode_hint: str | None = None,
        language: str | None = None,
        history: list[dict] | None = None,
    ) -> AnswerResult:
        prev_q = next((m["content"] for m in reversed(history or []) if m["role"] == "user"), None)
        routed = route_question(question, mode_hint=mode_hint, previous_question=prev_q)
        lang = resolve_language(routed, language)

        if routed.needs_clarification:
            return AnswerResult(
                answer=routed.clarification or "",
                sections={"answer": routed.clarification or ""},
                sources=[],
                mode=routed.mode,
                language=lang,
                domain=routed.domain,
                clarification_needed=True,
            )

        if routed.mode == "comparison":
            from app.services.comparison_service import ComparisonService

            return ComparisonService(self).answer_question(db, routed, lang, history)

        query = self.retrieval_query(routed, prev_q)
        chunks = self.retrieve_with_fallback(db, routed, query)
        if not chunks:
            return self.insufficient(routed, lang)

        if routed.mode == "union":
            system = render_system("union_explanation", lang)
            notes = self.union.extra_instructions(routed, lang)
        else:
            system = render_system("legal_answer", lang)
            notes = ""
        return self.generate_validated(routed, chunks, system, lang, history, notes)

    # ---- retrieval -----------------------------------------------
    @staticmethod
    def retrieval_query(routed: RoutedQuestion, prev_q: str | None) -> str:
        if prev_q and len(routed.keywords) < 3 and prev_q not in routed.normalized:
            return f"{prev_q} {routed.normalized}"
        return routed.normalized

    def retrieve_with_fallback(self, db: Session, routed: RoutedQuestion, query: str) -> list[RetrievedChunk]:
        filters = RetrievalFilters.from_routed(routed)
        chunks = self.retrieval.retrieve(db, query, filters, routed.article_refs)
        if not chunks and filters.document_types:
            # widen the document type only; never widen the legal status (current stays current)
            wider = RetrievalFilters.from_routed(routed)
            wider.document_types = None
            chunks = self.retrieval.retrieve(db, query, wider, routed.article_refs)
        return chunks

    # ---- generation + validation ---------------------------------
    def generate_validated(
        self,
        routed: RoutedQuestion,
        chunks: list[RetrievedChunk],
        system: str,
        lang: str,
        history: list[dict] | None,
        notes: str = "",
        extra: dict | None = None,
    ) -> AnswerResult:
        llm = get_llm_service()
        user = build_user_prompt(routed, chunks, lang, history, notes)
        top = max((c.score for c in chunks), default=0.0)
        try:
            raw = llm.generate(system, user)
            result = validate_answer(raw, chunks, routed)
            retried = False
            if not result.passed:
                feedback = "; ".join(i.message for i in result.critical)
                raw = llm.generate(
                    system,
                    user + f"\n\nYour previous answer failed validation: {feedback}\n"
                    "Rewrite it using only the CONTEXT, keep every claim cited with [S#], and fix these problems.",
                )
                result = validate_answer(raw, chunks, routed)
                retried = True
        except LLMError as exc:
            log.warning("llm unavailable: %s", exc)
            return self.sources_only(routed, chunks, lang, "llm_down", extra)

        if result.insufficient:
            res = self.insufficient(routed, lang)
            res.validation = self.validation_dict(result)
            return res
        if not result.passed:
            res = self.sources_only(routed, chunks, lang, "fallback", extra)
            res.validation = self.validation_dict(result)
            res.retried = retried
            return res

        indices = result.cited_indices
        sources = [source_payload(i, chunks[i - 1]) for i in indices]
        low = top < settings.low_confidence_threshold or retried
        sections = parse_sections(raw)
        answer_md, final_sections = compose_final(sections, sources, lang, routed, low)
        return AnswerResult(
            answer=answer_md,
            sections=final_sections,
            sources=sources,
            mode=routed.mode,
            language=lang,
            domain=routed.domain,
            high_risk=routed.high_risk,
            low_confidence=low,
            validation=self.validation_dict(result),
            retrieved=chunks,
            extra=extra or {},
            top_score=top,
            retried=retried,
        )

    # ---- non-answer outcomes ------------------------------------
    def insufficient(self, routed: RoutedQuestion, lang: str) -> AnswerResult:
        t = TEXTS[lang]
        body = t["insufficient"] + ("\n\n" + t["risk"] if routed.high_risk else "")
        return AnswerResult(
            answer=body,
            sections={"answer": body},
            sources=[],
            mode=routed.mode,
            language=lang,
            domain=routed.domain,
            high_risk=routed.high_risk,
            low_confidence=True,
            insufficient=True,
        )

    def sources_only(self, routed: RoutedQuestion, chunks: list[RetrievedChunk], lang: str, kind: str, extra: dict | None) -> AnswerResult:
        t = TEXTS[lang]
        sources = [source_payload(i, c) for i, c in enumerate(chunks[:5], start=1)]
        sections = {"answer": t[kind]}
        answer_md, final_sections = compose_final(sections, sources, lang, routed, low_confidence=True)
        return AnswerResult(
            answer=answer_md,
            sections=final_sections,
            sources=sources,
            mode=routed.mode,
            language=lang,
            domain=routed.domain,
            high_risk=routed.high_risk,
            low_confidence=True,
            retrieved=chunks,
            extra=extra or {},
            fallback_used=True,
            top_score=max((c.score for c in chunks), default=0.0),
        )

    @staticmethod
    def validation_dict(v: ValidationResult) -> dict:
        return {
            "passed": v.passed,
            "issues": [{"code": i.code, "severity": i.severity, "message": i.message} for i in v.issues],
        }


_rag: RagService | None = None


def get_rag_service() -> RagService:
    global _rag
    if _rag is None:
        _rag = RagService()
    return _rag

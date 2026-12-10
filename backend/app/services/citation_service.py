"""Build the numbered CONTEXT for the LLM and the user-facing source/citation objects."""
import re

from app.services.types import RetrievedChunk

_CITE = re.compile(r"\[S(\d+)\]")


def build_context(chunks: list[RetrievedChunk]) -> str:
    blocks = []
    for i, c in enumerate(chunks, start=1):
        eff = f"{c.effective_from or '-'} to {c.effective_to or 'present'}"
        side = f" | SIDE: {c.side}" if c.side else ""
        head = (
            f"[S{i}] DOCUMENT: {c.document_title} | YEAR: {c.year} | STATUS: {c.status} | TYPE: {c.document_type} "
            f"| JURISDICTION: {c.jurisdiction} | REFERENCE: {c.label}"
            + (f" ({c.heading})" if c.heading and c.heading not in c.label else "")
            + f" | VERSION: {c.version_label or '-'} | EFFECTIVE: {eff}{side}"
        )
        blocks.append(f"{head}\nTEXT: {c.text}\n")
    return "\n".join(blocks)


def cited_indices(answer: str, n_sources: int) -> list[int]:
    seen: dict[int, None] = {}
    for m in _CITE.finditer(answer):
        idx = int(m.group(1))
        if 1 <= idx <= n_sources:
            seen[idx] = None
    return list(seen)


def source_payload(index: int, c: RetrievedChunk) -> dict:
    return {
        "index": index,
        "tag": f"S{index}",
        "provision_id": c.provision_id,
        "document_id": c.document_id,
        "document_title": c.document_title,
        "year": c.year,
        "status": c.status,
        "document_type": c.document_type,
        "jurisdiction": c.jurisdiction,
        "reference": c.label,
        "heading": c.heading,
        "page": c.page,
        "version": c.version_label,
        "source_authority": c.source_authority,
        "source_url": c.source_url,
        "relevance": c.score,
        "side": c.side,
        "excerpt": (c.text[:420] + "...") if len(c.text) > 420 else c.text,
    }


def render_source_section(sources: list[dict], language: str) -> str:
    lines = []
    for s in sources:
        auth = f" - {s['source_authority']}" if s.get("source_authority") else ""
        lines.append(f"- [{s['tag']}] {s['document_title']} ({s['year']}), {s['reference']} - {s['status']}{auth}")
    return "\n".join(lines)

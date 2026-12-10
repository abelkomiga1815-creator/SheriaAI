import pytest

pytest.importorskip("sqlalchemy")
pytest.importorskip("httpx")

from app.services.citation_service import build_context, cited_indices, source_payload  # noqa: E402
from app.services.llm_service import MockLLM  # noqa: E402
from app.services.question_processor import route_question  # noqa: E402
from app.services.rag_service import compose_final, parse_sections, render_system  # noqa: E402
from app.services.types import RetrievedChunk  # noqa: E402
from app.services.validation_service import validate_answer  # noqa: E402


def make_chunk(i=1, status="CURRENT"):
    return RetrievedChunk(
        chunk_id=i, provision_id=i, document_id=1, version_id=1, document_title="Constitution of Tanzania", year=1977,
        status=status, document_type="CONSTITUTION", jurisdiction="TANZANIA", label=f"Article {i}",
        text="The President is the Head of State.", version_label="v1",
    )


def test_system_prompt_has_no_unfilled_placeholders():
    for name in ("legal_answer", "comparison", "union_explanation"):
        s = render_system(name, "sw", extra="x", table_columns="A | B")
        assert "{{" not in s
        assert "JIBU" in s


def test_parse_sections_and_compose_adds_source_and_disclaimer():
    text = "## JIBU\nRais ni Mkuu wa Nchi [S1].\n\n## KWA LUGHA RAHISI\nRais anaongoza nchi.\n\n## MUHIMU\nSoma ibara."
    sections = parse_sections(text)
    assert set(sections) == {"answer", "simple", "important"}
    chunks = [make_chunk()]
    sources = [source_payload(1, chunks[0])]
    routed = route_question("Rais ana mamlaka gani?")
    md, final = compose_final(sections, sources, "sw", routed, False)
    assert "## CHANZO" in md and "Article 1" in md
    assert "si ushauri wa wakili" in final["important"]


def test_mock_llm_output_passes_validation_end_to_end():
    chunks = [make_chunk(1), make_chunk(2)]
    routed = route_question("Rais ana mamlaka gani?")
    prompt = f"LANGUAGE: sw\nMODE: current\nQUESTION: {routed.normalized}\n\nCONTEXT:\n{build_context(chunks)}"
    out = MockLLM.generate("", prompt)
    v = validate_answer(out, chunks, routed)
    assert v.passed, [i.message for i in v.issues]
    assert cited_indices(out, 2)


def test_mock_llm_without_context_signals_insufficient():
    assert MockLLM.generate("", "LANGUAGE: en\nQUESTION: x\nCONTEXT:\n") == "INSUFFICIENT_EVIDENCE"

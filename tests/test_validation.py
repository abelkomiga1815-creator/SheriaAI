from app.services.question_processor import route_question
from app.services.types import RetrievedChunk
from app.services.validation_service import validate_answer


def chunk(status="CURRENT", label="Article 64", text="The Parliament has power to make laws.", side=None):
    return RetrievedChunk(
        chunk_id=1, provision_id=1, document_id=1, version_id=1, document_title="Constitution", year=1977,
        status=status, document_type="CONSTITUTION", jurisdiction="TANZANIA", label=label, text=text, side=side,
    )


GOOD = "## JIBU\nBunge lina mamlaka ya kutunga sheria [S1].\n\n## MSINGI WA KISHERIA\nIbara ya 64 [S1]"


def test_valid_answer_passes():
    r = route_question("Bunge lina mamlaka gani?")
    v = validate_answer(GOOD, [chunk()], r)
    assert v.passed and v.cited_indices == [1]


def test_insufficient_evidence_marker_is_accepted():
    r = route_question("Bunge lina mamlaka gani?")
    v = validate_answer("INSUFFICIENT_EVIDENCE", [chunk()], r)
    assert v.passed and v.insufficient


def test_unknown_citation_fails():
    r = route_question("Bunge lina mamlaka gani?")
    v = validate_answer("## JIBU\nNdiyo [S5].", [chunk()], r)
    assert not v.passed and any(i.code == "unknown_citation" for i in v.issues)


def test_missing_citations_fail():
    r = route_question("Bunge lina mamlaka gani?")
    v = validate_answer("## JIBU\nBunge lina mamlaka.", [chunk()], r)
    assert not v.passed and any(i.code == "no_citations" for i in v.issues)


def test_invented_article_number_fails():
    r = route_question("Bunge lina mamlaka gani?")
    v = validate_answer("## JIBU\nIbara ya 99 inasema hivyo [S1].", [chunk()], r)
    assert not v.passed and any(i.code == "unsupported_reference" for i in v.issues)


def test_invented_deadline_number_fails_but_number_in_context_passes():
    r = route_question("Notice ni siku ngapi?")
    bad = validate_answer("## JIBU\nNotice ni siku 28 [S1].", [chunk(text="Notice shall be given.")], r)
    assert not bad.passed and any(i.code == "unsupported_number" for i in bad.issues)
    ok = validate_answer("## JIBU\nNotice ni siku 28 [S1].", [chunk(text="Notice of 28 days shall be given.")], r)
    assert ok.passed


def test_current_mode_rejects_non_current_source():
    r = route_question("Bunge lina mamlaka gani?")
    v = validate_answer(GOOD, [chunk(status="PROPOSED")], r)
    assert not v.passed and any(i.code == "non_current_source" for i in v.issues)


def test_proposed_mode_requires_proposal_wording():
    r = route_question("Katiba Inayopendekezwa inasema nini kuhusu Bunge?")
    bad = validate_answer("## JIBU\nBunge lina mamlaka [S1].", [chunk(status="PROPOSED")], r)
    assert not bad.passed
    ok = validate_answer("## JIBU\nKatiba Inayopendekezwa (pendekezo) inasema Bunge lina mamlaka [S1].", [chunk(status="PROPOSED")], r)
    assert ok.passed


def test_comparison_needs_both_sides_flagged_as_warning():
    r = route_question("Tofauti kati ya Katiba ya 1977 na 2014 kuhusu Serikali ni zipi?")
    chunks = [chunk(side="A"), chunk(status="PROPOSED", side="B", label="Article 10")]
    text = "## LINGANISHO\n1977 [S1]; pendekezo la 2014 [S2]."
    v = validate_answer(text, chunks, r)
    assert v.passed and not v.warnings or all(w.code != "one_sided_citations" for w in v.warnings)
    one = validate_answer("## LINGANISHO\n1977 pekee, pendekezo [S1].", chunks, r)
    assert any(w.code == "one_sided_citations" for w in one.warnings)


def test_outcome_promise_and_lawyer_claim_fail():
    r = route_question("Nitashinda kesi?")
    v = validate_answer("## JIBU\nUtashinda kesi hakika [S1]. Kama wakili wako nakuhakikishia.", [chunk()], r)
    assert not v.passed
    codes = {i.code for i in v.issues}
    assert "outcome_promise" in codes and "lawyer_claim" in codes

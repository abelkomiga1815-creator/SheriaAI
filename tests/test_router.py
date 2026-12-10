from app.services.question_processor import detect_language, route_question


def test_language_detection():
    assert detect_language("Mwajiri anaweza kunifukuza bila notice?") == "sw"
    assert detect_language("Can my employer dismiss me without notice?") == "en"


def test_ordinary_question_is_current_law():
    r = route_question("Mwajiri anaweza kunifukuza kazi bila notice?")
    assert r.mode == "current"
    assert r.statuses == ["CURRENT"]
    assert r.domain == "labour"


def test_constitutional_question_defaults_to_1977_constitution():
    r = route_question("Katiba inasemaje kuhusu Rais?")
    assert r.mode == "current"
    assert r.domain == "constitutional"
    assert r.document_types == ["CONSTITUTION"]
    assert r.statuses == ["CURRENT"]  # never PROPOSED by default


def test_proposed_constitution_question():
    r = route_question("Katiba Inayopendekezwa ilisema nini kuhusu Bunge?")
    assert r.mode == "proposed"
    assert "PROPOSED" in r.statuses and "CURRENT" not in r.statuses
    assert r.years == [2014]


def test_comparison_question():
    r = route_question("Tofauti kati ya Katiba ya 1977 na 2014 kuhusu Serikali ni zipi?")
    assert r.mode == "comparison"
    assert set(["CURRENT", "PROPOSED"]) <= set(r.statuses)


def test_difference_between_non_constitution_concepts_is_not_comparison_mode():
    r = route_question("Tofauti kati ya mkataba wa kazi na mkataba wa biashara ni ipi?")
    assert r.mode != "comparison"


def test_historical_question():
    r = route_question("Historia ya sheria ya ardhi ilikuwaje zamani?")
    assert r.mode == "historical"
    assert "HISTORICAL" in r.statuses


def test_union_questions():
    r = route_question("Mambo ya Muungano ni yapi?")
    assert r.mode == "union" and r.union_mode == "current" and r.statuses == ["CURRENT"]
    h = route_question("Muungano ulianzaje?")
    assert h.mode == "union" and h.union_mode == "historical"
    assert "HISTORICAL" in h.statuses


def test_explicit_1977_does_not_trigger_history_or_proposed():
    r = route_question("Katiba ya 1977 inasemaje kuhusu uraia?")
    assert r.mode == "current"


def test_article_reference_extraction():
    r = route_question("Ibara ya 64 inasema nini? And what about Section 41?")
    assert ("article", "64") in r.article_refs
    assert ("section", "41") in r.article_refs


def test_high_risk_detection():
    r = route_question("Nimekamatwa na polisi, haki zangu ni zipi?")
    assert r.high_risk and "arrest_detention" in r.risk_topics


def test_ambiguous_new_constitution_asks_for_clarification():
    r = route_question("Katiba mpya inasemaje kuhusu haki za msingi?")
    assert r.needs_clarification and r.clarification


def test_mode_hint_overrides():
    r = route_question("Rais ana mamlaka gani?", mode_hint="proposed")
    assert r.mode == "proposed"

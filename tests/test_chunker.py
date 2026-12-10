from app.ingestion.document_chunker import chunk_provision, split_into_provisions
from app.ingestion.pdf_parser import ParsedPage, clean_pages

CONSTITUTION = """
PART I
The United Republic and its people
Article 1
The United Republic of Tanzania is one state and a sovereign united republic.
Article 2. Territory
(1) The territory of the United Republic consists of the whole of the mainland.
(2) Other provisions follow here for the second article.
Article 3
The United Republic is a democratic and socialist state which adheres to multi-party democracy.
Article 4
State authority in the United Republic shall be exercised by two organs.
""".strip()

ACT = """
THE EMPLOYMENT ACT
Preliminary provisions apply to every employer and employee within the territory of the country.
1. Short title
This Act may be cited as the Example Act.
2. Application
(1) This Act applies to all employees.
(2) It does not apply to the armed forces.
3. Interpretation
In this Act unless the context requires otherwise the following terms apply.
""".strip()


def test_constitution_articles_detected():
    provs = split_into_provisions([ParsedPage(1, CONSTITUTION)], "CONSTITUTION")
    arts = [p for p in provs if p.number]
    assert [p.number for p in arts] == ["1", "2", "3", "4"]
    assert all(p.kind == "ARTICLE" for p in arts)
    assert arts[1].heading == "Territory"
    assert arts[0].part and arts[0].part.startswith("Part I")


def test_numbered_sections_for_acts_are_monotonic():
    provs = split_into_provisions([ParsedPage(1, ACT)], "ACT")
    secs = [p for p in provs if p.number]
    assert [p.number for p in secs] == ["1", "2", "3"]
    assert all(p.kind == "SECTION" for p in secs)
    assert "(2) It does not apply" in secs[1].text


def test_unstructured_text_falls_back_to_pages():
    text = "This is an unnumbered historical narrative about the formation of the union. " * 10
    provs = split_into_provisions([ParsedPage(1, text), ParsedPage(2, text)], "HISTORICAL_DOCUMENT")
    assert provs and all(p.kind == "PAGE" for p in provs)
    assert provs[0].page_start == 1


def test_short_provision_single_chunk_and_long_is_split():
    assert chunk_provision("short text", 1800, 100) == ["short text"]
    long_text = "\n".join(f"({i}) " + "word " * 80 for i in range(1, 15))
    chunks = chunk_provision(long_text, 1000, 100)
    assert len(chunks) > 1
    assert all(len(c) <= 1300 for c in chunks)


def test_clean_pages_removes_page_numbers_and_headers():
    pages = [ParsedPage(i, f"CONSTITUTION OF TANZANIA\nSome real content on page {i}.\n{i}") for i in range(1, 7)]
    out = clean_pages(pages)
    assert "CONSTITUTION OF TANZANIA" not in out[0].text
    assert not out[0].text.strip().endswith("1")
    assert "Some real content" in out[0].text

"""Answer validator (spec section 4): source, citation, current-law and unsupported-claim checks.

Pure functions over dataclasses so the rules can be unit tested without a database.
"""
import re

from app.services.types import RetrievedChunk, RoutedQuestion, ValidationIssue, ValidationResult

INSUFFICIENT = "INSUFFICIENT_EVIDENCE"

_CITE = re.compile(r"\[S(\d+)\]")
_REF = re.compile(r"\b(?:article|art\.|ibara(?:\s+ya)?|section|sec\.|kifungu(?:\s+cha)?)\s+(\d{1,3}[A-Za-z]?)\b", re.I)
_UNIT_NUMBER = re.compile(
    r"(\d[\d,\.]*)\s*(?:days?|siku|months?|miezi|years?|miaka|weeks?|wiki|shillings?|tsh|tzs|%|percent|asilimia)\b",
    re.I,
)
_UNIT_FIRST_NUMBER = re.compile(r"\b(?:siku|miezi|miaka|wiki)\s+(?:zisizopungua\s+|kumi\s+na\s+)?(\d[\d,\.]*)", re.I)
_CURRENCY_NUMBER = re.compile(r"\b(?:tsh|tzs|shillings?)\.?\s*(\d[\d,\.]*)", re.I)
_OUTCOME_PROMISE = re.compile(
    r"(you will (?:definitely |certainly )?win|utashinda (?:kesi|hakika)|guaranteed (?:to win|outcome)|"
    r"uhakika wa kushinda|hakika utashinda|the court will (?:definitely|certainly))",
    re.I,
)
_LAWYER_CLAIM = re.compile(r"(as your (?:lawyer|advocate)|kama wakili wako|i represent you|nakuwakilisha)", re.I)
_PROPOSED_WORDS = re.compile(r"(inayopendekezwa|iliyopendekezwa|pendekezo|proposed|rasimu|draft)", re.I)
_PROPOSED_MENTION = re.compile(r"(katiba inayopendekezwa|proposed constitution|katiba ya 2014|2014 constitution)", re.I)


def _digits(s: str) -> str:
    return re.sub(r"[^\d]", "", s)


def validate_answer(answer: str, chunks: list[RetrievedChunk], routed: RoutedQuestion) -> ValidationResult:
    issues: list[ValidationIssue] = []
    text = (answer or "").strip()
    n = len(chunks)

    def add(code: str, sev: str, msg: str) -> None:
        issues.append(ValidationIssue(code, sev, msg))

    if text.upper().startswith(INSUFFICIENT):
        return ValidationResult(passed=True, issues=[], cited_indices=[], insufficient=True)

    if not text:
        add("empty_answer", "critical", "The model returned an empty answer.")
        return ValidationResult(False, issues)

    if n == 0:
        add("no_sources", "critical", "An answer was produced without any retrieved sources.")
        return ValidationResult(False, issues)

    # --- citation check -------------------------------------------------
    cited = [int(m) for m in _CITE.findall(text)]
    bad = sorted({i for i in cited if i < 1 or i > n})
    if bad:
        add("unknown_citation", "critical", f"Answer cites sources that were not provided: {bad}")
    valid_cited = sorted({i for i in cited if 1 <= i <= n})
    if not valid_cited:
        add("no_citations", "critical", "The answer contains no citations to the retrieved sources.")

    context_text = " ".join(f"{c.document_title} {c.label} {c.text}" for c in chunks)
    context_digits = {_digits(x) for x in re.findall(r"\d[\d,\.]*", context_text)}
    context_digits.discard("")

    # --- source check: Article/Section numbers must exist in the context -----
    allowed_refs = {c.label.split()[-1].upper() for c in chunks if c.label and c.label.split()[0] in ("Article", "Section")}
    allowed_refs |= {m.group(1).upper() for m in _REF.finditer(context_text)}
    for m in _REF.finditer(text):
        if m.group(1).upper() not in allowed_refs:
            add("unsupported_reference", "critical", f"The answer mentions '{m.group(0)}' which is not in the retrieved sources.")

    # --- unsupported-claim check: legally salient numbers --------------------
    question_digits = {_digits(x) for x in re.findall(r"\d[\d,\.]*", routed.original)}
    for pat in (_UNIT_NUMBER, _UNIT_FIRST_NUMBER, _CURRENCY_NUMBER):
        for m in pat.finditer(text):
            d = _digits(m.group(1))
            if d and d not in context_digits and d not in question_digits:
                add("unsupported_number", "critical", f"The figure '{m.group(0).strip()}' does not appear in the retrieved sources.")

    # --- current-law check -------------------------------------------------
    if routed.mode == "current" or (routed.mode == "union" and routed.union_mode == "current"):
        non_current = [c for c in chunks if c.status != "CURRENT"]
        if non_current:
            add("non_current_source", "critical", "A non-current source was used for a current-law question.")
        if _PROPOSED_MENTION.search(text) and not any(c.status == "PROPOSED" for c in chunks):
            add("unrequested_proposed", "warning", "The answer mentions the 2014 Proposed Constitution although it was not requested.")
    elif routed.mode == "proposed":
        if any(c.status == "CURRENT" for c in chunks):
            add("mixed_status", "warning", "A CURRENT source appeared in a proposed-constitution answer.")
        if any(c.status == "PROPOSED" for c in chunks) and not _PROPOSED_WORDS.search(text):
            add("proposed_not_flagged", "critical", "The answer does not state that the material is a proposal, not law in force.")
    elif routed.mode == "comparison":
        sides = {c.side for c in chunks if c.side}
        cited_sides = {chunks[i - 1].side for i in valid_cited}
        if len(sides) < 2:
            add("one_sided_comparison", "warning", "Only one side of the comparison had retrieved sources.")
        elif len(cited_sides) < 2:
            add("one_sided_citations", "warning", "The answer cites only one side of the comparison.")
        if any(c.status == "PROPOSED" for c in chunks) and not _PROPOSED_WORDS.search(text):
            add("proposed_not_flagged", "critical", "The comparison does not state that the proposed document is only a proposal.")

    # --- safety checks -----------------------------------------------------
    if _OUTCOME_PROMISE.search(text):
        add("outcome_promise", "critical", "The answer promises or predicts a case outcome.")
    if _LAWYER_CLAIM.search(text):
        add("lawyer_claim", "critical", "The answer presents itself as legal representation.")

    # --- format ----------------------------------------------------------------
    if not re.search(r"^##\s+\S", text, re.M):
        add("format", "warning", "The answer does not use the required section headings.")

    passed = not any(i.severity == "critical" for i in issues)
    return ValidationResult(passed=passed, issues=issues, cited_indices=valid_cited)

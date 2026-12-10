"""Question Processor / Router (spec sections 3, 6, 7).

Rule-based on purpose: deterministic, free, auditable. It detects
language, legal domain, mode (current / proposed / historical / comparison / union),
article references and high-risk topics, and derives the metadata filters for retrieval.
"""
import re
import unicodedata

from app.services.types import RoutedQuestion

VALID_MODES = ("current", "proposed", "historical", "comparison", "union")

SW_WORDS = set(
    """kwa ya wa na ni katika je nini gani sheria katiba mimi anaweza bila kuhusu haki mwajiri
    ninaweza naweza nina nimekamatwa yangu yake wake wao hii hiyo huu huo kama lakini au pia
    kuna hakuna sana tafadhali nisaidie eleza naomba mtu watu serikali rais bunge mahakama
    kufukuzwa kazi kazini ardhi nyumba mtoto watoto ndoa muungano zanzibar tofauti ipi yapi
    ilianzaje inasemaje ana wana ina zina kutoka hadi kati cha vya za la""".split()
)
EN_WORDS = set(
    """the is are was were what can could may does do did of and to in on for my your his her their
    law legal how why when who which about without with from between difference compare please
    explain tell me am i we they it this that there not be have has had will shall under right
    rights president government court employer employee""".split()
)

DOMAIN_KEYWORDS: dict[str, list[str]] = {
    "union": ["muungano", "union", "zanzibar", "tanganyika", "mapinduzi", "articles of union"],
    "constitutional": [
        "katiba", "constitution", "rais", "president", "bunge", "parliament", "haki za msingi",
        "bill of rights", "ibara", "uraia", "citizenship",
    ],
    "labour": [
        "mwajiri", "ajira", "mfanyakazi", "mshahara", "employer", "employee", "employment", "labour",
        "labor", "dismiss", "fukuzwa kazi", "kufukuzwa kazi", "terminate", "likizo", "retrench",
        "kupunguzwa kazi", "mkataba wa kazi", "notice",
    ],
    "land": ["ardhi", "kiwanja", "land", "plot", "hati miliki", "title deed", "shamba", "eneo"],
    "criminal": [
        "jinai", "polisi", "kukamatwa", "arrest", "detention", "mahabusu", "wizi", "theft", "murder",
        "mauaji", "jela", "bail", "dhamana", "crime", "criminal", "mshtakiwa", "kushtakiwa",
    ],
    "family": [
        "ndoa", "marriage", "talaka", "divorce", "mirathi", "inheritance", "watoto", "child",
        "custody", "malezi", "matunzo", "mke", "mume",
    ],
    "tenancy": ["pango", "mpangaji", "landlord", "tenant", "mwenye nyumba", "rent", "eviction", "kodi ya pango"],
    "business": ["biashara", "kampuni", "company", "brela", "leseni", "license", "business", "mkataba", "contract"],
    "tax": ["kodi", "tax", "tra", "vat", "ushuru"],
    "human_rights": ["haki za binadamu", "human rights", "uhuru", "freedom", "ubaguzi", "discrimination"],
    "courts": ["mahakama", "court", "rufaa", "appeal", "kesi", "case", "hukumu", "judgment"],
    "immigration": ["uhamiaji", "immigration", "visa", "pasipoti", "passport", "kibali cha kuishi"],
}

HIGH_RISK_PATTERNS: dict[str, str] = {
    "arrest_detention": r"\b(arrest\w*|detention|detain\w*|kukamat\w+|nimekamatwa|mahabusu|police|polisi)\b",
    "criminal": r"\b(criminal|jinai|murder|mauaji|rape|ubakaji|theft|wizi|mshtakiwa|kushtakiwa|charged)\b",
    "violence": r"\b(violence|ukatili|vurugu|assault|kupigwa|domestic abuse|unyanyasaji)\b",
    "child_protection": r"\b(child abuse|child protection|unyanyasaji wa mtoto|mtoto aliyeachwa|custody|malezi ya mtoto)\b",
    "eviction": r"\b(evict\w*|kufukuzwa nyumba|kufukuzwa kwenye nyumba|kuondolewa kwenye nyumba|kubomolewa)\b",
    "immigration": r"\b(immigration|uhamiaji|deport\w*|visa|kufukuzwa nchini|pasipoti|passport)\b",
    "deadline": r"\b(deadline|limitation period|muda wa rufaa|time limit|appeal period|muda wa kukata rufaa)\b",
    "bail": r"\b(bail|dhamana)\b",
}

_RE_COMPARE = re.compile(
    r"\b(compare|comparison|compared|difference|differences|differ|differs|versus|vs\.?|linganisha|ulinganisho|linganisho|tofauti)\b",
    re.I,
)
_RE_PROPOSED = re.compile(
    r"(pendekezw|proposed|rasimu|draft constitution|katiba mpya|new constitution|\b2014\b)", re.I
)
_RE_EXPLICIT_PROPOSED = re.compile(r"(pendekezw|proposed|rasimu|draft constitution|\b2014\b)", re.I)
_RE_1977 = re.compile(r"\b1977\b")
_RE_2014 = re.compile(r"\b2014\b")
_RE_CONSTITUTION = re.compile(r"(katiba|constitution)", re.I)
_RE_HISTORY = re.compile(
    r"(historia|history|historical|kihistoria|ilianzaje|ulianzaje|ilianza|ilianzishwa|ulianza|zamani|"
    r"origin|background|iliundwa|ilitungwa lini|waasisi|founding|repealed|iliyofutwa|ilifutwa|"
    r"before independence|kabla ya uhuru|1964)",
    re.I,
)
_RE_ARTICLE = re.compile(r"\b(?:article|art\.?|ibara(?:\s+ya)?)\s*(\d{1,3}[A-Za-z]?)\b", re.I)
_RE_SECTION = re.compile(r"\b(?:section|sec\.?|kifungu(?:\s+cha)?)\s*(\d{1,3}[A-Za-z]?)\b", re.I)
_RE_YEAR = re.compile(r"\b(1[89]\d{2}|20\d{2})\b")

_STOP = SW_WORDS | EN_WORDS


def normalize_question(text: str) -> str:
    """Normalise whitespace/unicode without changing meaning."""
    text = unicodedata.normalize("NFC", text or "")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def tokenize(text: str) -> list[str]:
    return re.findall(r"[^\W_]+", text.lower(), flags=re.UNICODE)


def keywords_from(text: str) -> list[str]:
    seen: dict[str, None] = {}
    for tok in tokenize(text):
        if len(tok) >= 3 and tok not in _STOP and not tok.isdigit():
            seen[tok] = None
    return list(seen)


def detect_language(text: str) -> str:
    toks = tokenize(text)
    sw = sum(1 for t in toks if t in SW_WORDS)
    en = sum(1 for t in toks if t in EN_WORDS)
    if sw == 0 and en == 0:
        return "en"
    if sw >= 2 and en >= 2 and max(sw, en) < 1.6 * min(sw, en):
        return "mixed"
    if sw > en:
        return "sw"
    if en > sw:
        return "en"
    return "mixed"


def detect_domain(text: str) -> str:
    low = text.lower()
    best, best_score = "general", 0
    for domain, words in DOMAIN_KEYWORDS.items():
        score = sum(1 for w in words if re.search(rf"(?<!\w){re.escape(w)}", low))
        if score > best_score:
            best, best_score = domain, score
    return best


def detect_risk(text: str) -> list[str]:
    return [name for name, pat in HIGH_RISK_PATTERNS.items() if re.search(pat, text, flags=re.I)]


def extract_article_refs(text: str) -> list[tuple[str, str]]:
    refs: list[tuple[str, str]] = []
    for m in _RE_ARTICLE.finditer(text):
        refs.append(("article", m.group(1).upper()))
    for m in _RE_SECTION.finditer(text):
        refs.append(("section", m.group(1).upper()))
    return refs


def route_question(question: str, mode_hint: str | None = None, previous_question: str | None = None) -> RoutedQuestion:
    normalized = normalize_question(question)
    language = detect_language(normalized)
    low = normalized.lower()

    # Very short follow-ups inherit context from the previous user question.
    context_text = normalized
    if previous_question and len(keywords_from(normalized)) < 3:
        context_text = f"{normalize_question(previous_question)} {normalized}"

    refs = extract_article_refs(normalized)
    kws = keywords_from(context_text)
    domain = detect_domain(context_text)
    risk = detect_risk(context_text)

    routed = RoutedQuestion(
        original=question,
        normalized=normalized,
        language=language,
        domain=domain,
        article_refs=refs,
        keywords=kws,
        high_risk=bool(risk),
        risk_topics=risk,
    )

    # --- clarification (only for genuinely under-specified input) ---
    if len(kws) == 0 and not refs and len(tokenize(normalized)) < 3:
        routed.needs_clarification = True
        routed.clarification = (
            "Tafadhali eleza swali lako kwa undani zaidi ili nitafute kifungu sahihi cha sheria."
            if language == "sw"
            else "Please describe your question in a little more detail so I can find the right legal provision."
        )
        return routed

    has_const = bool(_RE_CONSTITUTION.search(low))
    has_1977 = bool(_RE_1977.search(low))
    has_2014 = bool(_RE_2014.search(low))
    has_proposed = bool(_RE_PROPOSED.search(low))
    explicit_proposed = bool(_RE_EXPLICIT_PROPOSED.search(low))
    is_compare = bool(_RE_COMPARE.search(low))
    is_history = bool(_RE_HISTORY.search(low))
    is_union = domain == "union" or bool(re.search(r"(muungano|zanzibar|tanganyika|articles of union)", low))

    mode = "current"
    if mode_hint in VALID_MODES:
        mode = mode_hint
    elif (is_compare and has_const and (has_1977 or has_proposed)) or (has_1977 and has_2014):
        mode = "comparison"
    elif has_const and explicit_proposed and not is_compare:
        mode = "proposed"
    elif explicit_proposed and not is_union and domain in ("constitutional", "general"):
        mode = "proposed"
    elif is_union:
        mode = "union"
    elif is_history:
        mode = "historical"

    # "katiba mpya" alone is ambiguous: ask instead of guessing (spec 3.2)
    if (
        mode_hint is None
        and mode == "current"
        and re.search(r"(katiba mpya|new constitution)", low)
        and not explicit_proposed
        and not _RE_1977.search(low)
    ):
        routed.needs_clarification = True
        routed.clarification = (
            "Je, unamaanisha Katiba Inayopendekezwa ya 2014 (pendekezo, haijaanza kutumika) au Katiba ya sasa ya 1977?"
            if language == "sw"
            else "Do you mean the 2014 Proposed Constitution (a proposal, not in force) or the current 1977 Constitution?"
        )
        return routed

    routed.mode = mode
    year_hits = [int(y) for y in _RE_YEAR.findall(normalized)]

    if mode == "current":
        routed.statuses = ["CURRENT"]
        if domain == "constitutional":
            routed.document_types = ["CONSTITUTION"]
    elif mode == "proposed":
        routed.statuses = ["PROPOSED", "HISTORICAL"]
        routed.document_types = ["CONSTITUTION"]
        routed.years = [2014]
    elif mode == "historical":
        routed.statuses = ["HISTORICAL", "SUPERSEDED", "REPEALED", "CURRENT"]
        if year_hits:
            routed.years = sorted(set(year_hits))
    elif mode == "comparison":
        routed.statuses = ["CURRENT", "PROPOSED", "HISTORICAL"]
        routed.document_types = ["CONSTITUTION"]
    elif mode == "union":
        routed.domain = "union"
        if is_history:
            routed.union_mode = "historical"
            routed.statuses = ["HISTORICAL", "SUPERSEDED", "CURRENT"]
        else:
            routed.union_mode = "current"
            routed.statuses = ["CURRENT"]
        routed.document_types = ["UNION", "CONSTITUTION", "ZANZIBAR", "ACT", "HISTORICAL_DOCUMENT"]

    return routed

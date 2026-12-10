"""Split legal text by structure (Part / Chapter / Article / Section) then into embedding-sized chunks.

Heuristics target the layout of Tanzanian legislation:
  * "Article 64" / "Ibara ya 64" / "Section 3" / "Kifungu cha 3" on their own line
  * numbered provisions such as "64.-(1) ..." or "3. Application of this Act"
  * "PART II", "Chapter One", "SEHEMU YA PILI", "SURA YA KWANZA" headings
Always review the extracted structure in the admin preview before publishing.
"""
import re
from dataclasses import dataclass

from app.ingestion.pdf_parser import ParsedPage

_HEADING = re.compile(
    r"^\s*(PART|Part|CHAPTER|Chapter|SEHEMU|Sehemu|SURA|Sura)\b\s+([A-Za-z0-9IVXLC]+(?:\s+(?:YA|ya)\s+[A-Za-z]+)?)\s*[:.\-–—]?\s*(.*)$"
)
_EXPLICIT = re.compile(
    r"^\s*(Article|ARTICLE|Ibara ya|Ibara|IBARA|Section|SECTION|Kifungu cha|Kifungu|KIFUNGU)\s+(\d{1,3}[A-Z]?)\s*(?:[.:\-–—]\s*(.*))?$"
)
_NUMBERED = re.compile(r"^\s*(\d{1,3}[A-Z]?)\.\s*[-–—]?\s*(?:\((\d{1,2})\))?\s*(\S.*)$")
_SUBSECTION_BREAK = re.compile(r"\n(?=\(\w{1,4}\)\s)")


@dataclass
class ParsedProvision:
    ordinal: int
    kind: str  # ARTICLE | SECTION | PREAMBLE | PAGE
    number: str | None
    part: str | None
    chapter: str | None
    heading: str | None
    text: str
    page_start: int | None


def _num_key(num: str) -> tuple[int, str]:
    m = re.match(r"(\d+)([A-Z]?)", num)
    return (int(m.group(1)), m.group(2)) if m else (0, "")


def split_into_provisions(pages: list[ParsedPage], document_type: str = "ACT") -> list[ParsedProvision]:
    default_kind = "ARTICLE" if document_type == "CONSTITUTION" else "SECTION"
    provisions: list[ParsedProvision] = []
    part = chapter = None
    cur: dict | None = None
    last_num = 0
    preamble: list[str] = []
    preamble_page = pages[0].number if pages else None

    def flush():
        nonlocal cur
        if cur is not None:
            text = _tidy("\n".join(cur["lines"]))
            if text:
                provisions.append(
                    ParsedProvision(
                        ordinal=len(provisions),
                        kind=cur["kind"],
                        number=cur["number"],
                        part=cur["part"],
                        chapter=cur["chapter"],
                        heading=cur["heading"],
                        text=text,
                        page_start=cur["page"],
                    )
                )
        cur = None

    for pg in pages:
        for raw in pg.text.splitlines():
            line = raw.strip()
            if not line:
                if cur is not None:
                    cur["lines"].append("")
                continue

            h = _HEADING.match(line)
            if h and len(line) < 120:
                label = f"{h.group(1).title()} {h.group(2)}".strip()
                title = h.group(3).strip()
                full = f"{label}: {title}" if title else label
                if h.group(1).lower() in ("part", "sehemu"):
                    part = full
                else:
                    chapter = full
                continue

            m = _EXPLICIT.match(line)
            if m:
                kind = "ARTICLE" if m.group(1).lower().startswith(("article", "ibara")) else "SECTION"
                num = m.group(2)
                flush()
                cur = _new(kind, num, m.group(3), part, chapter, pg.number, line)
                last_num = _num_key(num)[0]
                continue

            n = _NUMBERED.match(line)
            if n:
                num = n.group(1)
                base, suffix = _num_key(num)
                accept = (
                    (last_num == 0 and base in (1, 2))
                    or base == last_num + 1
                    or last_num < base <= last_num + 3
                    or (suffix and last_num <= base <= last_num + 1)
                )
                if accept:
                    flush()
                    rest = n.group(3)
                    heading = rest if (n.group(2) is None and len(rest) <= 120) else None
                    cur = _new(default_kind, num, heading, part, chapter, pg.number, line)
                    last_num = base
                    continue

            if cur is None:
                preamble.append(line)
            else:
                cur["lines"].append(line)
    flush()

    pre_text = _tidy("\n".join(preamble))
    if len(pre_text) > 80:
        provisions.insert(
            0,
            ParsedProvision(0, "PREAMBLE", None, None, None, "Preamble", pre_text, preamble_page),
        )

    # Documents without recognisable numbering (e.g. historical papers): one provision per page.
    if len([p for p in provisions if p.number]) < 3:
        provisions = [
            ParsedProvision(i, "PAGE", None, None, None, None, _tidy(pg.text), pg.number)
            for i, pg in enumerate([p for p in pages if p.text.strip()])
        ]

    for i, p in enumerate(provisions):
        p.ordinal = i
    return provisions


def _new(kind, num, heading, part, chapter, page, first_line) -> dict:
    return {
        "kind": kind,
        "number": num,
        "part": part,
        "chapter": chapter,
        "heading": (heading or "").strip() or None,
        "page": page,
        "lines": [first_line],
    }


def _tidy(text: str) -> str:
    """Join wrapped lines but keep sub-section starts such as "(2)" / "(a)" on their own lines."""
    text = re.sub(r"\n(?!\s*\n)(?!\(\w{1,4}\)\s)", " ", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{2,}", "\n\n", text)
    return text.strip()


def chunk_provision(text: str, max_chars: int = 1800, overlap: int = 150) -> list[str]:
    """Return one chunk when the provision is short, else split at sub-section/paragraph boundaries."""
    text = text.strip()
    if len(text) <= max_chars:
        return [text] if text else []

    units: list[str] = []
    for para in re.split(r"\n\s*\n", text):
        units.extend(_SUBSECTION_BREAK.split(para))
    # break any oversized unit on sentence boundaries, then hard-split on words
    flat: list[str] = []
    for u in units:
        u = u.strip()
        if not u:
            continue
        if len(u) <= max_chars:
            flat.append(u)
            continue
        for sent in re.split(r"(?<=[.;:])\s+", u):
            while len(sent) > max_chars:
                cut = sent.rfind(" ", 0, max_chars)
                cut = cut if cut > 0 else max_chars
                flat.append(sent[:cut].strip())
                sent = sent[cut:].strip()
            if sent:
                flat.append(sent)

    chunks: list[str] = []
    buf = ""
    for u in flat:
        if buf and len(buf) + len(u) + 1 > max_chars:
            chunks.append(buf.strip())
            tail = buf[-overlap:] if overlap else ""
            tail = tail[tail.find(" ") + 1 :] if " " in tail else tail
            buf = f"{tail} {u}" if tail else u
        else:
            buf = f"{buf}\n{u}" if buf else u
    if buf.strip():
        chunks.append(buf.strip())
    return chunks

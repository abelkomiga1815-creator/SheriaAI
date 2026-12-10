"""PDF/text extraction and cleaning (spec section 16)."""
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path


class IngestionError(Exception):
    pass


@dataclass
class ParsedPage:
    number: int
    text: str


_PAGE_NUM = re.compile(r"^\s*[-–—]?\s*(?:page\s*)?\d{1,4}\s*(?:of\s*\d{1,4})?\s*[-–—]?\s*$", re.I)


def parse_file(path: str) -> list[ParsedPage]:
    p = Path(path)
    if not p.exists():
        raise IngestionError(f"File not found: {path}")
    suffix = p.suffix.lower()
    if suffix == ".pdf":
        pages = _parse_pdf(p)
    elif suffix in (".txt", ".md"):
        pages = [ParsedPage(1, p.read_text(encoding="utf-8", errors="replace"))]
    else:
        raise IngestionError(f"Unsupported file type: {suffix} (use PDF or TXT)")
    pages = clean_pages(pages)
    total_chars = sum(len(pg.text) for pg in pages)
    if not pages or total_chars < 200 or (suffix == ".pdf" and total_chars / len(pages) < 80):
        raise IngestionError(
            "Very little text could be extracted. The PDF may be scanned images; run OCR first "
            "(for example with ocrmypdf) and upload the searchable PDF."
        )
    return pages


def _parse_pdf(path: Path) -> list[ParsedPage]:
    from pypdf import PdfReader

    try:
        reader = PdfReader(str(path))
    except Exception as exc:  # noqa: BLE001
        raise IngestionError(f"Could not open PDF: {exc}") from exc
    pages: list[ParsedPage] = []
    for i, page in enumerate(reader.pages, start=1):
        try:
            text = page.extract_text() or ""
        except Exception:  # noqa: BLE001
            text = ""
        pages.append(ParsedPage(i, text))
    return pages


def clean_pages(pages: list[ParsedPage]) -> list[ParsedPage]:
    """Remove repeated headers/footers and stray page numbers, fix hyphenation."""
    line_counts: Counter[str] = Counter()
    for pg in pages:
        for line in {ln.strip() for ln in pg.text.splitlines() if ln.strip()}:
            if len(line) < 80:
                line_counts[line] += 1
    repeated = {ln for ln, c in line_counts.items() if len(pages) >= 4 and c >= max(3, int(len(pages) * 0.5))}

    cleaned: list[ParsedPage] = []
    for pg in pages:
        lines = [ln.rstrip() for ln in pg.text.replace("\r", "").splitlines()]
        # page numbers only at the very top/bottom of a page
        idxs = [i for i, ln in enumerate(lines) if ln.strip()]
        edge = set(idxs[:2] + idxs[-2:])
        kept = []
        for i, ln in enumerate(lines):
            s = ln.strip()
            if s in repeated:
                continue
            if i in edge and _PAGE_NUM.match(s):
                continue
            kept.append(ln)
        text = "\n".join(kept)
        text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)  # de-hyphenate line breaks
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n{3,}", "\n\n", text).strip()
        cleaned.append(ParsedPage(pg.number, text))
    return cleaned

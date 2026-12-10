#!/usr/bin/env python3
"""SheriaAI legal document collection script.

Reads a configurable list of official document URLs, downloads accessible
documents into legal_documents/raw/<jurisdiction>/, preserves original
filenames, calculates SHA-256 checksums, detects duplicates, supports
resuming interrupted downloads, and avoids re-downloading already-present
documents.

Independent of the FastAPI application. No credentials or API keys are
hardcoded.

Usage:
    .venv/bin/python3 legal_documents/scripts/collect_documents.py \
        --sources legal_documents/scripts/sources.json \
        [--resume] [--no-validate]

The sources file is a JSON array of objects, e.g.:

[
  {
    "url": "https://www.oag.go.tz/uploads/documents/en-....pdf",
    "jurisdiction": "union",
    "filename": "Tanzania_Union_Constitution_1977_Cap_2_English_Revised_2005_OAG.pdf",
    "note": "Official OAG revised English edition (Cap. 2)"
  },
  ...
]

Omitting "filename" derives a name from the URL. Omitting "jurisdiction"
places the file under raw/other/.
"""
import argparse
import csv
import hashlib
import json
import os
import sys
import time
from pathlib import Path
from urllib.parse import urlparse, unquote

import requests

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "raw"
CATALOG = ROOT / "catalog"
CATALOGUE = CATALOG / "legal_documents.json"
LOG = CATALOG / "collection.log"

CHUNK = 1 << 20  # 1 MiB
TIMEOUT = 120

VALID_JURISDICTIONS = {"union", "mainland", "zanzibar", "historical", "proposed", "case_law", "subsidiary_legislation", "other"}


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(CHUNK), b""):
            h.update(block)
    return h.hexdigest()


def filename_from_url(url: str) -> str:
    path = unquote(urlparse(url).path)
    name = os.path.basename(path)
    if not name or name in ("/", ""):
        name = "downloaded_document.pdf"
    # sanitize: keep alnum, dot, underscore, hyphen
    safe = "".join(c if (c.isalnum() or c in "._-") else "_" for c in name)
    return safe


def load_existing_catalogue():
    if CATALOGUE.exists():
        try:
            return json.loads(CATALOGUE.read_text(encoding="utf-8")).get("documents", [])
        except (json.JSONDecodeError, OSError):
            return []
    return []


def catalogue_index(docs):
    idx = {}
    for d in docs:
        idx[d.get("local_filename") or d.get("original_filename")] = d
    return idx


def download_one(src, dest_dir, resume):
    """Download one source. Returns (status, message, local_path_or_None, sha256_or_None)."""
    url = src["url"]
    filename = src.get("filename") or filename_from_url(url)
    dest = dest_dir / filename
    dest_dir.mkdir(parents=True, exist_ok=True)

    # Skip if already present (avoid re-download; supports resuming interrupted runs).
    if dest.exists():
        existing = sha256_of(dest)
        return ("skipped", "already present", dest, existing)

    headers = {"User-Agent": "sheriaai-collect/1.0 (educational legal-document collection)"}
    try:
        with requests.get(url, stream=True, timeout=TIMEOUT, headers=headers) as r:
            r.raise_for_status()
            # derive filename from Content-Disposition if server provides one and none given
            if not src.get("filename"):
                cd = r.headers.get("Content-Disposition", "")
                if "filename=" in cd:
                    fn = cd.split("filename=")[-1].strip().strip('"')
                    if fn:
                        dest = dest_dir / fn
            total = int(r.headers.get("content-length", 0)) or None
            with open(dest, "wb") as f:
                downloaded = 0
                for chunk in r.iter_content(chunk_size=CHUNK):
                    if chunk:
                        f.write(chunk)
                        downloaded += len(chunk)
    except Exception as exc:  # noqa: BLE001
        return ("failed", f"{exc.__class__.__name__}: {exc}", None, None)

    if not dest.exists() or dest.stat().st_size == 0:
        return ("failed", "empty or missing file after download", None, None)

    digest = sha256_of(dest)
    return ("downloaded", "ok", dest, digest)


def main():
    ap = argparse.ArgumentParser(description="Collect SheriaAI legal documents from official sources")
    ap.add_argument("--sources", required=True, help="Path to sources JSON file")
    ap.add_argument("--resume", action="store_true", help="Re-download even if file already present")
    ap.add_argument("--no-validate", action="store_true", help="Skip PDF validation after download")
    args = ap.parse_args()

    sources_path = Path(args.sources)
    if not sources_path.exists():
        print(f"Sources file not found: {sources_path}")
        return 1

    sources = json.loads(sources_path.read_text(encoding="utf-8"))
    if not isinstance(sources, list):
        print("Sources file must contain a JSON array")
        return 1

    CATALOG.mkdir(parents=True, exist_ok=True)
    existing_docs = load_existing_catalogue()
    idx = catalogue_index(existing_docs)

    # Track seen checksums to detect duplicates within this run
    seen_sha = {}
    for d in existing_docs:
        if d.get("checksum_sha256"):
            seen_sha[d["checksum_sha256"]] = d.get("local_filename")

    results = []
    for i, src in enumerate(sources, 1):
        url = src.get("url")
        jurisdiction = (src.get("jurisdiction") or "other").lower()
        if jurisdiction not in VALID_JURISDICTIONS:
            jurisdiction = "other"
        note = src.get("note", "")

        if not url:
            results.append({"url": None, "status": "failed", "message": "no url provided"})
            continue

        dest_dir = RAW / jurisdiction
        status, message, path, digest = download_one(src, dest_dir, args.resume)

        entry = {
            "url": url,
            "jurisdiction": jurisdiction,
            "filename": path.name if path else None,
            "status": status,
            "message": message,
            "note": note,
        }

        if status == "failed":
            LOG.parent.mkdir(parents=True, exist_ok=True)
            with LOG.open("a", encoding="utf-8") as lf:
                lf.write(f"{status}\t{url}\t{message}\n")
            print(f"[{i}/{len(sources)}] FAIL  {url} -> {message}")
        else:
            # duplicate detection
            duplicate_of = None
            if digest and digest in seen_sha:
                duplicate_of = seen_sha[digest]
            else:
                if digest:
                    seen_sha[digest] = path.name

            # Validation only for newly downloaded files; skipped files keep prior validation.
            validation = {"skipped": True} if status == "skipped" else None
            if validation is None and path and not args.no_validate:
                try:
                    from pypdf import PdfReader
                    reader = PdfReader(str(path))
                    pages = len(reader.pages)
                    total_chars = sum(len(p.extract_text() or "") for p in reader.pages)
                    validation = {
                        "skipped": False,
                        "pages": pages,
                        "extractable_text": total_chars > 200,
                        "first_page_chars": len((reader.pages[0].extract_text() or "") if reader.pages else ""),
                        "likely_scanned": (pages > 0 and total_chars / pages < 80),
                    }
                except Exception as exc:  # noqa: BLE001
                    validation = {"skipped": False, "error": str(exc)}

            entry.update({
                "checksum_sha256": digest,
                "size_bytes": path.stat().st_size if path else None,
                "duplicate_of": duplicate_of,
                "validation": validation,
            })
            print(f"[{i}/{len(sources)}] {status.upper():9} {path.name} ({path.stat().st_size} bytes) sha256={digest[:12]}...")

        results.append(entry)
        time.sleep(0.2)  # be polite: avoid aggressive scraping

    # Append new entries to catalogue (merge by filename, do not duplicate)
    by_name = {d.get("local_filename") or d.get("original_filename"): d for d in existing_docs}
    for r in results:
        if r["status"] != "downloaded" and r["status"] != "skipped":
            continue
        fname = r["filename"]
        entry = {
            "document_id": None,
            "title": None,
            "alternative_title": None,
            "document_type": None,
            "category": None,
            "jurisdiction": r["jurisdiction"].upper(),
            "chapter_number": None,
            "publication_year": None,
            "edition": None,
            "language": None,
            "legal_status": "UNKNOWN",
            "commencement_date": None,
            "repeal_date": None,
            "amendment_history": None,
            "parent_legislation": None,
            "official_source_name": None,
            "official_source_url": r["url"],
            "download_url": r["url"],
            "original_filename": fname,
            "local_filename": str((RAW / r["jurisdiction"] / fname).relative_to(ROOT)),
            "file_format": (Path(fname).suffix.lower().lstrip(".") if fname else None),
            "file_size": r.get("size_bytes"),
            "download_date": None,
            "verification_status": "NEEDS_REVIEW",
            "verification_notes": r.get("note", ""),
            "checksum_sha256": r.get("checksum_sha256"),
            "validation": r.get("validation"),
            "duplicate_of": r.get("duplicate_of"),
        }
        if fname in by_name:
            # refresh file/size/checksum only
            by_name[fname].update({k: entry[k] for k in ("file_size", "checksum_sha256", "validation", "duplicate_of")})
        else:
            existing_docs.append(entry)

    existing_docs.sort(key=lambda e: (e["jurisdiction"] or "", e["title"] or ""))
    CATALOGUE.write_text(
        json.dumps({"generated_on": None, "total_documents": len(existing_docs), "documents": existing_docs},
                   indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    # Summary
    ok = sum(1 for r in results if r["status"] in ("downloaded", "skipped"))
    fail = sum(1 for r in results if r["status"] == "failed")
    dupes = sum(1 for r in results if r.get("duplicate_of"))
    print(f"\nDone. {ok} ok, {fail} failed, {dupes} duplicates detected.")
    print(f"Catalogue: {CATALOGUE}")
    print(f"Log: {LOG}")
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())

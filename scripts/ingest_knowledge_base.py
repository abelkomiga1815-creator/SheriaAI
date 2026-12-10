"""Ingest documents listed in knowledge_base/manifest.json.

Put VERIFIED official PDFs under knowledge_base/<category>/..., describe them in the manifest
(see knowledge_base/manifest.example.json), then run:

    python scripts/ingest_knowledge_base.py [--manifest path] [--publish]

Documents whose file checksum is already ingested are skipped, so the script is safe to re-run.
New content for an existing document should be added as a new version (admin API) rather than here.
"""
import argparse
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

import _bootstrap  # noqa: F401
from sqlalchemy import select

from app.core.database import SessionLocal
from app.ingestion.indexer import ingest_version, missing_metadata, publish_version
from app.models.legal_document import LegalDocument
from app.models.legal_version import LegalVersion

ROOT = Path(__file__).resolve().parent.parent


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default=str(ROOT / "knowledge_base" / "manifest.json"))
    ap.add_argument("--publish", action="store_true", help="publish documents that pass the quality check")
    args = ap.parse_args()

    manifest = Path(args.manifest)
    if not manifest.exists():
        print(f"Manifest not found: {manifest}\nCopy knowledge_base/manifest.example.json to manifest.json and edit it.")
        sys.exit(1)
    entries = json.loads(manifest.read_text(encoding="utf-8"))["documents"]

    db = SessionLocal()
    try:
        for e in entries:
            file_path = Path(e["file"])
            path = (manifest.parent / file_path).resolve()
            if not path.exists():
                path = (ROOT / file_path).resolve()
            if not path.exists():
                print(f"SKIP  {e['title']}: file not found ({path})")
                continue
            digest = sha256(path)
            if db.scalar(select(LegalVersion).where(LegalVersion.file_sha256 == digest)):
                print(f"SKIP  {e['title']}: already ingested")
                continue

            doc = LegalDocument(
                title=e["title"],
                short_name=e.get("short_name"),
                year=e["year"],
                status=e["status"].upper(),
                document_type=e["document_type"].upper(),
                jurisdiction=e.get("jurisdiction", "TANZANIA").upper(),
                language=e.get("language", "EN").upper(),
                domain=e.get("domain"),
                source_authority=e.get("source_authority"),
                source_url=e.get("source_url"),
                description=e.get("description"),
                effective_from=date.fromisoformat(e["effective_from"]) if e.get("effective_from") else None,
            )
            db.add(doc)
            db.flush()
            version = LegalVersion(
                document_id=doc.id,
                version_label=e.get("version_label", "v1"),
                status=doc.status,
                effective_from=doc.effective_from,
                file_path=str(path),
                file_sha256=digest,
            )
            db.add(version)
            db.flush()
            print(f"INGEST {e['title']} ...")
            try:
                stats = ingest_version(db, version.id)
            except Exception as exc:  # noqa: BLE001
                db.rollback()
                print(f"  FAILED: {exc}")
                continue
            print(f"  {stats}")
            if args.publish:
                missing = missing_metadata(doc, version)
                if missing:
                    print(f"  NOT published, missing metadata: {missing}")
                elif not stats["quality_ok"]:
                    print("  NOT published: quality check failed, review the structure in the admin preview")
                else:
                    publish_version(db, version.id)
                    print("  published")
            db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    main()

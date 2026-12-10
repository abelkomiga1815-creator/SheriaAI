#!/usr/bin/env python3
"""Build the SheriaAI ingestion manifest and stage verified documents into the
existing knowledge_base/ tree (the project's single ingestion location).

Reads legal_documents/catalog/legal_documents.json, classifies each VERIFIED
document into a knowledge_base category folder, copies the PDF there, and writes:

  legal_documents/catalog/ingestion_manifest.json   (staging manifest, task spec s9)
  knowledge_base/manifest.json                      (feeds existing scripts/ingest_knowledge_base.py)

Documents are NOT automatically published (ingest --publish must be run by an
admin after review). Unverified / failed-validation documents are listed but not
staged for active law.
"""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "catalog"
KB = ROOT.parent / "knowledge_base"  # project-level knowledge_base

CATALOGUE = CATALOG / "legal_documents.json"

# Map catalogue category -> knowledge_base folder
CATEGORY_TO_KB = {
    "Constitutional and Foundational Law": "constitution",
    "Proposed Constitutional Documents": "constitution/proposed_constitution_2014",
    "Union Matters": "union",
    "Criminal Law": "acts",
    "Civil Law and Judiciary": "acts",
    "Human Rights": "acts",
    "Family and Employment": "acts",
    "Land and Property": "acts",
    "Commercial and Financial Law": "acts",
    "Digital and Technology Law": "acts",
}

# Map catalogue document_type -> knowledge_base document_type (constants.py vocabulary)
KB_TYPE = {
    "CONSTITUTION": "CONSTITUTION",
    "ACT": "ACT",
    "UNION": "UNION",
    "REGULATION": "REGULATION",
    "GOVERNMENT_NOTICE": "GOVERNMENT_NOTICE",
    "COURT_DECISION": "COURT_DECISION",
    "HISTORICAL_DOCUMENT": "HISTORICAL_DOCUMENT",
    "ZANZIBAR": "ZANZIBAR",
    "OTHER": "OTHER",
}

# domain hints per title keyword (best effort; left null where uncertain)
DOMAIN_HINTS = {
    "constitution": "constitutional",
    "interpretation of laws": "constitutional",
    "articles of union": "union",
    "zanzibar": "constitutional",
    "penal code": "criminal",
    "criminal procedure": "criminal",
    "evidence act": "criminal",
    "civil procedure": "civil",
    "magistrates": "civil",
    "appellate jurisdiction": "civil",
    "judicature": "civil",
    "basic rights": "human_rights",
    "commission for human rights": "human_rights",
    "law of the child": "human_rights",
    "persons with disabilities": "human_rights",
    "law of marriage": "family",
    "land act": "land",
    "village land": "land",
    "land registration": "land",
    "land disputes": "land",
    "employment": "labour",
    "companies": "commercial",
    "law of contract": "commercial",
    "sale of goods": "commercial",
    "tax administration": "tax",
    "banking and financial institutions": "financial",
    "fair competition": "commercial",
    "electronic and postal communications": "digital",
    "personal data protection": "digital",
    "prevention of terrorism": "criminal",
    "anti-money laundering": "criminal",
    "drug control": "criminal",
}


def domain_for(title: str) -> str | None:
    t = (title or "").lower()
    for key, dom in DOMAIN_HINTS.items():
        if key in t:
            return dom
    return None


def short_name(title: str) -> str | None:
    if not title:
        return None
    t = title
    for old, new in [
        ("Constitution of the United Republic of Tanzania, 1977", "Katiba 1977"),
        ("Interpretation of Laws Act", "Interpretation of Laws Act"),
        ("Articles of Union between Tanganyika and Zanzibar, 1964", "Hati za Muungano 1964"),
        ("Proposed Constitution of the United Republic of Tanzania, 2014", "Katiba Inayopendekezwa 2014"),
        ("Constitution of Zanzibar, 1984", "Katiba ya Zanzibar 1984"),
    ]:
        if old.lower() in t.lower():
            return new
    return title.split(",")[0].split(" Act")[0].split(" Code")[0][:60]


def main():
    if not CATALOGUE.exists():
        print(f"Catalogue not found: {CATALOGUE}")
        sys.exit(1)
    catalogue = json.loads(CATALOGUE.read_text(encoding="utf-8"))
    docs = catalogue["documents"]

    staging = {
        "generated_on": catalogue.get("generated_on"),
        "note": "Staging manifest. Copy verified PDFs into knowledge_base/<category>/ and review before running scripts/ingest_knowledge_base.py --publish. "
        "Documents with status PROPOSED/HISTORICAL are staged as non-operative law.",
        "documents": [],
    }

    kb_entries = []
    kb_docs_dir = KB  # knowledge_base root

    for doc in docs:
        status = doc.get("verification_status")
        valid = doc.get("validation", {})
        file_path = Path(doc["local_filename"])
        src = ROOT / file_path
        if not src.exists():
            print(f"SKIP (missing file): {file_path}")
            continue

        # Determine kb category folder
        kb_folder = CATEGORY_TO_KB.get(doc.get("category"), "acts")
        dest_dir = KB / kb_folder
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / file_path.name

        # Copy (preserve original; do not modify content)
        if not dest.exists():
            shutil.copy2(src, dest)
        else:
            # verify identical
            if dest.read_bytes() != src.read_bytes():
                print(f"CONFLICT (different content, same name): {dest}")

        # Effective-from date
        eff = doc.get("commencement_date")

        kb_entry = {
            "title": doc.get("title"),
            "short_name": short_name(doc.get("title")),
            "year": doc.get("publication_year"),
            "status": doc.get("legal_status"),
            "document_type": KB_TYPE.get(doc.get("document_type"), "ACT"),
            "jurisdiction": doc.get("jurisdiction", "TANZANIA"),
            "language": doc.get("language", "EN"),
            "domain": domain_for(doc.get("title")) or doc.get("domain"),
            "source_authority": doc.get("official_source_name"),
            "source_url": doc.get("official_source_url"),
            "version_label": doc.get("edition") or "v1",
            "effective_from": eff,
            "description": doc.get("verification_notes"),
            "file": str((KB / kb_folder / file_path.name).relative_to(ROOT.parent)),
        }
        kb_entries.append(kb_entry)

        staging["documents"].append({
            "document_id": doc.get("document_id"),
            "title": doc.get("title"),
            "document_type": doc.get("document_type"),
            "category": doc.get("category"),
            "jurisdiction": doc.get("jurisdiction"),
            "legal_status": doc.get("legal_status"),
            "language": doc.get("language"),
            "verification_status": status,
            "checksum_sha256": doc.get("checksum_sha256"),
            "local_filename": str(file_path),
            "knowledge_base_file": kb_entry["file"],
            "ready_for_ingestion": status == "VERIFIED_OFFICIAL" and valid.get("readable_pdf") and valid.get("extractable_text"),
            "requires_ocr": valid.get("likely_scanned", False),
            "requires_metadata_review": status != "VERIFIED_OFFICIAL",
            "notes": doc.get("verification_notes"),
        })

    # Write ingestion manifest (task spec s9)
    manifest_path = CATALOG / "ingestion_manifest.json"
    manifest_path.write_text(json.dumps(staging, indent=2, ensure_ascii=False), encoding="utf-8")

    # Write knowledge_base/manifest.json (existing ingestion format)
    kb_manifest = {"documents": kb_entries}
    kb_manifest_path = KB / "manifest.json"
    kb_manifest_path.write_text(json.dumps(kb_manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    ready = sum(1 for d in staging["documents"] if d["ready_for_ingestion"])
    ocr = sum(1 for d in staging["documents"] if d["requires_ocr"])
    print(f"Staging manifest -> {manifest_path}")
    print(f"Knowledge base manifest -> {kb_manifest_path}")
    print(f"Staged {len(staging['documents'])} documents into knowledge_base/")
    print(f"Ready for ingestion: {ready} | Requires OCR: {ocr}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

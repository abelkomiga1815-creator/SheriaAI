# SheriaAI Tanzania — Knowledge Base Ingestion Report

**Date:** 2026-12-10  
**Database:** `sheria` on `127.0.0.1:5432`  
**Manifest:** `knowledge_base/manifest.json`

## Result

The initial import completed for all 33 manifest documents. PostgreSQL verification found 33 `LegalDocument` records, 33 associated `LegalVersion` records, all published. No documents failed.

| Metric | Verified count |
|---|---:|
| Documents imported | 33 |
| Documents published to the Knowledge Base | 33 |
| CURRENT documents | 32 |
| PROPOSED documents | 1 |
| HISTORICAL or other non-current documents | 0 |
| Provisions extracted | 4,098 |
| Chunks generated | 7,713 |
| Embeddings generated and stored in pgvector | 7,713 |

All stored vectors have 384 dimensions. The Proposed Constitution of 2014 remains `PROPOSED` on both its document and version records; it was not promoted to `CURRENT`.

## Backup

The pre-import PostgreSQL custom-format backup was created without overwriting an existing file and verified with `pg_restore --list`:

`/home/abel/.copilot/session-state/5af74677-3f52-452b-9bac-62b34df0a8b9/files/sheria-preingestion-20261210T183004Z.dump`

The archive is non-empty (48,543 bytes; 131 archive entries).

## Audit and safety checks

- All 33 manifest paths resolve to files. Their SHA-256 checksums match the validated catalogue; all hashes are unique.
- All manifest required publication metadata is present. Jurisdiction, language, document type, status, version label, and supplied descriptive/source metadata match the manifest.
- Jurisdiction totals are 32 `TANZANIA` and 1 `ZANZIBAR`. The Zanzibar Constitution is mapped to `ZANZIBAR`; the Union documents and 1977 Union Constitution are mapped to `TANZANIA`.
- The existing database contained no legal documents or related versions before import.
- Post-import checks found no duplicate document titles, file hashes, provision ordinals, or chunk indices.
- A second run of the ingestion command skipped all 33 documents as already ingested. Counts remained 33 documents, 33 versions, 4,098 provisions, 7,713 chunks, and 7,713 embeddings.
- The script help exposes no dry-run or validation-only option. `--publish` invokes the publication lifecycle: it marks the version and its chunks as published/searchable. The implementation copies the document status to the version and does not change `PROPOSED` to `CURRENT`.
- Current-law questions are routed with a `CURRENT` status filter. The proposed query path selects `PROPOSED`/`HISTORICAL`; the 2014 proposal therefore cannot be returned as current law through those routes.

The manifest used repository-root-prefixed PDF paths, while the importer originally resolved paths relative to the manifest directory. A root-relative fallback was added to `scripts/ingest_knowledge_base.py`; existing manifest-relative paths continue to work. Without this correction, the command would have skipped all 33 files.

## Retrieval verification

The existing RAG retrieval service was called directly using current-law and proposed-law routes:

- Current Constitution probe: 5 chunks returned, all from the 1977 Constitution and all marked `CURRENT`.
- Proposed Constitution probe: 1 chunk returned, from the 2014 proposal and marked `PROPOSED`.

No returned result had a status inconsistent with its route.

## Issues and limitations

- No failed documents, duplicate records, or jurisdiction/status mismatches were found.
- `effective_from` is absent from the manifest for the Penal Code, Proposed Constitution of 2014, and Sale of Goods Act. This field is optional under the existing publication rules; it was preserved as null rather than inferred.
- The configured embedding provider is `hash`, the app's documented offline/demo provider. It generated valid 384-dimensional pgvector records, but these are deterministic bag-of-words vectors, not semantic embeddings. The retrieval probes succeeded, but semantic retrieval quality is not established by this import.
- PDF extraction completed for all documents with no parser exceptions or failed quality checks. During ingestion, pypdf emitted 1,759 warnings that `fontTools` is required to fully parse certain CFF Type1 font encodings. These warnings did not stop extraction; text-encoding fidelity for affected font content was not independently certified here.

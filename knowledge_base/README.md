# Knowledge base

Place **verified** official documents here, organised by category:

| Folder | Content |
|---|---|
| `constitution/constitution_1977/` | Constitution of the United Republic of Tanzania, 1977 (status CURRENT) |
| `constitution/proposed_constitution_2014/` | Proposed Constitution, 2014 (status PROPOSED) |
| `acts/` | Acts of Parliament |
| `regulations/` | Regulations and subsidiary legislation |
| `government_notices/` | Government Notices |
| `court_decisions/` | Case law (only where reuse is permitted) |
| `union/` | Articles of Union and Union documents |
| `zanzibar/` | Zanzibar legal sources |

No legal texts are bundled with this project. Each document must be checked against an authoritative source
before production use (spec section 30). Describe each file in `manifest.json`
(start from `manifest.example.json`) and run `python scripts/ingest_knowledge_base.py --publish`,
or upload through the admin dashboard.

Scanned PDFs need OCR first (for example `ocrmypdf in.pdf out.pdf`).

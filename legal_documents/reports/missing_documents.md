# SheriaAI Tanzania — Missing Documents Report

**Generated:** 2026-12-10  
**Companion to:** `legal_documents/reports/collection_report.md`

This list documents important Tanzanian legal instruments that were **discovered but not downloaded**, **not yet discovered**, or **unavailable from official sources** during this collection round. It does NOT claim comprehensive coverage.

---

## A. Discovered but NOT downloaded (retry needed)

These documents were located on official sources but the download did not succeed in this round. Retry from the official source URL.

| Document | Jurisdiction | Category | Official source URL | Notes |
|---|---|---|---|---|
| Labour Institutions Act (Cap. 300) | Tanzania | Family and Employment | https://elibrary.osg.go.tz/items/e24c1752-942a-43a6-8fb3-2bfe2e9dfebc | Direct file download returned non-PDF content; retry with alternate source |
| Electronic Transactions Act (Cap. 442) | Tanzania | Digital and Technology Law | https://elibrary.osg.go.tz/items/8a267f22-7929-4422-b2b3-5d3cecdd8310/full | mof.go.tz download failed; retry OSG e-Library |
| Law of Limitation Act (Cap. 89) | Tanzania | Civil Law and Judiciary | https://elibrary.osg.go.tz/items/9626aa00-402d-475a-8fe7-89c868909a10/full | Not yet downloaded |

---

## B. Not yet discovered / not collected

### Zanzibar-specific legislation (non-Union matters)
Never assume a Mainland law applies to Zanzibar. The following Zanzibar instruments are priority additions:

| Document (suggested) | Jurisdiction | Category | Status |
|---|---|---|---|
| Zanzibar Penal Code | Zanzibar | Criminal Law | Not discovered |
| Zanzibar Criminal Procedure Act | Zanzibar | Criminal Law | Not discovered |
| Zanzibar Land Act | Zanzibar | Land and Property | Not discovered |
| Zanzibar Land Registration Act | Zanzibar | Land and Property | Not discovered |
| Zanzibar Employment / Labour Act | Zanzibar | Family and Employment | Not discovered |
| Zanzibar Kadhis' Courts Act | Zanzibar | Civil Law and Judiciary | Not discovered |
| Zanzibar Broadcasting Commission Act | Zanzibar | Digital and Technology Law | Not discovered |
| Zanzibar Human Rights / Good Governance instrument | Zanzibar | Human Rights | Not discovered |

Official Zanzibar sources to search: zanzibarassembly.go.tz (House of Representatives), agcz.go.tz (Zanzibar Attorney General), zanzibar.go.tz.

### Case law and judicial decisions
| Document (suggested) | Jurisdiction | Category | Status |
|---|---|---|---|
| Court of Appeal of Tanzania — leading constitutional decisions | Tanzania | Case Law | Not collected |
| High Court of Tanzania — selected decisions | Tanzania | Case Law | Not collected |
| High Court of Zanzibar — selected decisions | Zanzibar | Case Law | Not collected |

Official source: emaktaba.judiciary.go.tz (Judiciary e-Maktaba). Only collect decisions where reuse is permitted.

### Subsidiary legislation
| Document (suggested) | Jurisdiction | Category | Parent legislation |
|---|---|---|---|
| Regulations under Penal Code (Cap. 16) | Tanzania | Subsidiary | Penal Code |
| Regulations under Criminal Procedure Act (Cap. 20) | Tanzania | Subsidiary | Criminal Procedure Act |
| Regulations under Evidence Act (Cap. 6) | Tanzania | Subsidiary | Evidence Act |
| Regulations under Land Act (Cap. 113) | Tanzania | Subsidiary | Land Act |
| Regulations under Village Land Act (Cap. 114) | Tanzania | Subsidiary | Village Land Act |
| Regulations under Electronic and Postal Communications Act (Cap. 306) | Tanzania | Subsidiary | EPCA |
| Regulations under Personal Data Protection Act (Cap. 44) | Tanzania | Subsidiary | PDPA |
| Government Gazettes / Government Notices | Tanzania/Zanzibar | Subsidiary | Various |

Official source: OAG MIS, Government Printer, parliament.go.tz (subsidiary legislation page).

### Historical legal documents
| Document (suggested) | Jurisdiction | Category | Status |
|---|---|---|---|
| Previous editions of the Constitution of the United Republic of Tanzania | Tanzania | Historical | Not collected |
| Drugs and Prevention of Illicit Traffic in Drugs Act (repealed) | Tanzania | Historical | Not collected |
| Previous revised editions of principal Acts | Tanzania/Zanzibar | Historical | Not collected |

---

## C. Unavailable from official sources

None confirmed unavailable in this round. All documents that were discovered and targeted were eventually obtained from an official source (alternative official sources were used where the first URL failed).

---

## D. Legal status uncertainties

| Document | Uncertainty |
|---|---|
| Proposed Constitution 2014 | Confirmed PROPOSED (passed by Constituent Assembly 8 Oct 2014; referendum never held). Never operative law. Must not be published as CURRENT. |
| Labour Institutions Act / Electronic Transactions Act / Law of Limitation Act | Status not yet confirmed (documents not retrieved). Likely CURRENT pending verification. |

---

## E. Recommended next steps

1. Retry the three downloads in section A from alternate official sources.
2. Prioritize Zanzibar-specific legislation (section B) — do not extrapolate Mainland laws to Zanzibar.
3. Collect case law and subsidiary legislation (sections B) from official judiciary and OAG/Government Printer sources.
4. Collect historical/repealed documents for the Historical collection.
5. After retrieval, re-run `legal_documents/scripts/generate_catalogue.py` and `legal_documents/scripts/generate_ingestion_manifest.py` to update the catalogue and ingestion manifest.

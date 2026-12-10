#!/usr/bin/env python3
"""Validate downloaded legal documents and generate the catalogue (JSON + CSV).

Scans legal_documents/raw/*/, validates each PDF (exists, non-empty, readable,
extractable text, scanned detection), computes SHA-256, detects duplicates, and
writes:

  legal_documents/catalog/legal_documents.json
  legal_documents/catalog/legal_documents.csv

Metadata for each document is embedded below (researched against official
sources). Missing values are null; nothing is fabricated.
"""
import csv
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "raw"
CATALOG = ROOT / "catalog"

try:
    from pypdf import PdfReader
except ImportError as exc:  # pragma: no cover
    print(f"ERROR: pypdf not available: {exc}")
    sys.exit(1)

# ---------------------------------------------------------------------------
# Document metadata (researched against official sources; null = unavailable)
# Keys must match the local_filename in legal_documents/raw/*/.
# ---------------------------------------------------------------------------
META = {
    # -------------------------- UNION -------------------------------------
    "Tanzania_Union_Constitution_1977_Cap_2_English_Revised_2005_OAG.pdf": {
        "document_id": "TZ-UN-001",
        "title": "Constitution of the United Republic of Tanzania, 1977",
        "alternative_title": "Katiba ya Jamhuri ya Muungano wa Tanzania ya Mwaka 1977",
        "document_type": "CONSTITUTION",
        "category": "Constitutional and Foundational Law",
        "jurisdiction": "TANZANIA",
        "chapter_number": "2",
        "publication_year": 1977,
        "edition": "Revised Edition 2005 (consolidating amendments up to the 14th Amendment of 2005)",
        "language": "EN",
        "legal_status": "CURRENT",
        "commencement_date": "1977-04-26",
        "repeal_date": None,
        "amendment_history": "Amended by Acts Nos. 14 of 1979; 1 and 28 of 1980; 21 of 1982; 15 of 1984; 14 and 16 of 1990; 4 and 20 of 1992; 7 of 1993; 7 and 34 of 1994; 12 of 1995; 3 of 2000; 1 of 2005; G.N. Nos. 133 of 2001 and 150 of 2005.",
        "parent_legislation": None,
        "official_source_name": "Office of the Attorney General (OAG), United Republic of Tanzania",
        "official_source_url": "https://www.oag.go.tz/uploads/documents/en-1771930283-THE%20CONSTITUTION%20OF%20THE%20UNITED%20REPUBLIC%20OF%20TANZANIA.pdf",
        "download_url": "https://www.oag.go.tz/uploads/documents/en-1771930283-THE%20CONSTITUTION%20OF%20THE%20UNITED%20REPUBLIC%20OF%20TANZANIA.pdf",
        "verification_status": "VERIFIED_OFFICIAL",
        "verification_notes": "Official OAG revised English edition (Cap. 2 of the Laws), Chapter 2 of the Laws 2005, printed under section 4 of the Laws Revision Act, Cap. 4. Applies to Mainland Tanzania and Zanzibar (Art. 152(3)).",
    },
    "Tanzania_Union_Interpretation_of_Laws_Act_Cap_1_Revised_2015_OSG.pdf": {
        "document_id": "TZ-UN-002",
        "title": "Interpretation of Laws Act",
        "alternative_title": None,
        "document_type": "ACT",
        "category": "Constitutional and Foundational Law",
        "jurisdiction": "TANZANIA",
        "chapter_number": "1",
        "publication_year": 2004,
        "edition": "Revised Edition 2015 (revised up to 31 December 2015)",
        "language": "EN",
        "legal_status": "CURRENT",
        "commencement_date": "2004-09-01",
        "repeal_date": None,
        "amendment_history": "Acts Nos. 4 of 1996; 17 of 1996; 7 of 2018; 13 of 2019; 3 of 2020; 6 of 2020; 1 of 2021; 3 of 2023.",
        "parent_legislation": None,
        "official_source_name": "Office of the Solicitor General (OSG), United Republic of Tanzania",
        "official_source_url": "https://www.osg.go.tz/uploads/documents/sw-1763369568-cap.%201%20The%20Interpretation%20of%20Laws%20Act.pdf",
        "download_url": "https://www.osg.go.tz/uploads/documents/sw-1763369568-cap.%201%20The%20Interpretation%20of%20Laws%20Act.pdf",
        "verification_status": "VERIFIED_OFFICIAL",
        "verification_notes": "Official OSG PDF, Cap. 1 R.E., Principal Legislation, revised up to 31 December 2015, printed under authority of section 4 of the Laws Revision Act, Cap. 4.",
    },
    "Tanzania_Union_Articles_of_Union_1964_English_vpo_k.pdf": {
        "document_id": "TZ-UN-003",
        "title": "Articles of Union between Tanganyika and Zanzibar, 1964",
        "alternative_title": "Makufuku ya Muungano",
        "document_type": "UNION",
        "category": "Union Matters",
        "jurisdiction": "TANZANIA",
        "chapter_number": None,
        "publication_year": 1964,
        "edition": None,
        "language": "EN",
        "legal_status": "CURRENT",
        "commencement_date": "1964-04-26",
        "repeal_date": None,
        "amendment_history": None,
        "parent_legislation": None,
        "official_source_name": "Vice President's Office (VPO), United Republic of Tanzania",
        "official_source_url": "https://www.vpo.go.tz/uploads/publications/en-1592553829-articles_of_union.pdf",
        "download_url": "https://www.vpo.go.tz/uploads/publications/en-1592553829-articles_of_union.pdf",
        "verification_status": "VERIFIED_OFFICIAL",
        "verification_notes": "Official VPO PDF of the Articles of Union signed 22 April 1964 at Zanzibar; ratified by the Union of Tanganyika and Zanzibar Act, 1964 (Act No. 22 of 1964). Foundation document of the United Republic.",
    },
    # ------------------------- PROPOSED ----------------------------------
    "Tanzania_Proposed_Constitution_2014_Swahili_sheria_go_tz.pdf": {
        "document_id": "TZ-PROP-001",
        "title": "Proposed Constitution of the United Republic of Tanzania, 2014",
        "alternative_title": "Katiba Inayopendekezwa, 2014",
        "document_type": "CONSTITUTION",
        "category": "Proposed Constitutional Documents",
        "jurisdiction": "TANZANIA",
        "chapter_number": None,
        "publication_year": 2014,
        "edition": None,
        "language": "SW",
        "legal_status": "PROPOSED",
        "commencement_date": None,
        "repeal_date": None,
        "amendment_history": None,
        "parent_legislation": None,
        "official_source_name": "Ministry of Constitution and Legal Affairs (MoCLA), United Republic of Tanzania",
        "official_source_url": "https://www.sheria.go.tz/uploads/documents/sw-1675241310-sw1489132625-katiba%20inayopendekezwa.pdf",
        "download_url": "https://www.sheria.go.tz/uploads/documents/sw-1675241310-sw1489132625-katiba%20inayopendekezwa.pdf",
        "verification_status": "VERIFIED_OFFICIAL",
        "verification_notes": "Official MoCLA Swahili PDF. Passed by the Constituent Assembly on 8 October 2014 but the referendum was never held; never in force. NOT operative law. Toleo certified by Samuel J. Sitta, Chairman of the Constituent Assembly, 2 October 2014.",
    },
    # ------------------------ ZANZIBAR ------------------------------------
    "Zanzibar_Constitution_1984_Swahili_Toleo_2010_sheria_go_tz.pdf": {
        "document_id": "ZAN-001",
        "title": "Constitution of Zanzibar, 1984",
        "alternative_title": "Katiba ya Zanzibar ya 1984",
        "document_type": "CONSTITUTION",
        "category": "Constitutional and Foundational Law",
        "jurisdiction": "ZANZIBAR",
        "chapter_number": None,
        "publication_year": 1984,
        "edition": "Toleo la 2010 (consolidating amendments up to 13 August 2010)",
        "language": "SW",
        "legal_status": "CURRENT",
        "commencement_date": "1985-01-12",
        "repeal_date": None,
        "amendment_history": "Consolidated edition (Toleo la 2010) incorporating amendments from 1985 to 13 August 2010.",
        "parent_legislation": None,
        "official_source_name": "Ministry of Constitution and Legal Affairs (MoCLA), United Republic of Tanzania",
        "official_source_url": "https://www.sheria.go.tz/uploads/documents/sw-1675241093-sw1489729212-Katiba_ya_Zanzibar_ya_1984_(Toleo_la_2010)_sw.pdf",
        "download_url": "https://www.sheria.go.tz/uploads/documents/sw-1675241093-sw1489729212-Katiba_ya_Zanzibar_ya_1984_(Toleo_la_2010)_sw.pdf",
        "verification_status": "VERIFIED_OFFICIAL",
        "verification_notes": "Official MoCLA Swahili PDF, Toleo la 2010. Enacted by the House of Representatives on 9 October 1984; came into operation 12 January 1985. Zanzibar-specific constitution (non-Union matters).",
    },
    # ------------------------ MAINLAND ------------------------------------
    "Tanzania_Mainland_Penal_Code_Cap_16_Revised_2022_sheria_go_tz.pdf": {
        "document_id": "TZ-ML-001",
        "title": "Penal Code",
        "alternative_title": None,
        "document_type": "ACT",
        "category": "Criminal Law",
        "jurisdiction": "TANZANIA",
        "chapter_number": "16",
        "publication_year": 1930,
        "edition": "Revised Edition 2022 (revised up to 15 June 2022)",
        "language": "EN",
        "legal_status": "CURRENT",
        "commencement_date": None,
        "repeal_date": None,
        "amendment_history": "Ordinance No. 11 of 1930 (as amended); revised up to 15 June 2022.",
        "parent_legislation": None,
        "official_source_name": "Ministry of Constitution and Legal Affairs (MoCLA) / sherira.go.tz",
        "official_source_url": "https://www.sheria.go.tz/uploads/documents/sw-1677665965-THE%20PENAL%20CODE.pdf",
        "download_url": "https://www.sheria.go.tz/uploads/documents/sw-1677665965-THE%20PENAL%20CODE.pdf",
        "verification_status": "VERIFIED_OFFICIAL",
        "verification_notes": "Official MoCLA PDF, Cap. 16 R.E. 2022, Principal Legislation. Government Notice No. 461 of 24/6/2022.",
    },
    "Tanzania_Mainland_Criminal_Procedure_Act_Cap_20_Revised_2022_sheria_go_tz.pdf": {
        "document_id": "TZ-ML-002",
        "title": "Criminal Procedure Act",
        "alternative_title": None,
        "document_type": "ACT",
        "category": "Criminal Law",
        "jurisdiction": "TANZANIA",
        "chapter_number": "20",
        "publication_year": 1985,
        "edition": "Revised Edition 2022 (revised up to 15 June 2022)",
        "language": "EN",
        "legal_status": "CURRENT",
        "commencement_date": "1985-11-01",
        "repeal_date": None,
        "amendment_history": "Act No. 9 of 1985 and subsequent amendments listed in the document.",
        "parent_legislation": None,
        "official_source_name": "Ministry of Constitution and Legal Affairs (MoCLA) / sherira.go.tz",
        "official_source_url": "https://www.sheria.go.tz/uploads/documents/sw-1677670371-THE%20CRIMINAL%20PROCEDURE%20ACT.pdf",
        "download_url": "https://www.sheria.go.tz/uploads/documents/sw-1677670371-THE%20CRIMINAL%20PROCEDURE%20ACT.pdf",
        "verification_status": "VERIFIED_OFFICIAL",
        "verification_notes": "Official MoCLA PDF, Cap. 20 R.E. 2022, Principal Legislation. G.N. No. 461 of 24/6/2022.",
    },
    "Tanzania_Mainland_Evidence_Act_Cap_6_Revised_2022_sheria_go_tz.pdf": {
        "document_id": "TZ-ML-003",
        "title": "Evidence Act",
        "alternative_title": None,
        "document_type": "ACT",
        "category": "Criminal Law",
        "jurisdiction": "TANZANIA",
        "chapter_number": "6",
        "publication_year": 1967,
        "edition": "Revised Edition 2022 (revised up to 15 June 2022)",
        "language": "EN",
        "legal_status": "CURRENT",
        "commencement_date": "1967-07-01",
        "repeal_date": None,
        "amendment_history": "Act No. 6 of 1967 and subsequent amendments listed in the document.",
        "parent_legislation": None,
        "official_source_name": "Ministry of Constitution and Legal Affairs (MoCLA) / sherira.go.tz",
        "official_source_url": "https://www.sheria.go.tz/uploads/documents/sw-1677670450-THE%20EVIDENCE%20ACT.pdf",
        "download_url": "https://www.sheria.go.tz/uploads/documents/sw-1677670450-THE%20EVIDENCE%20ACT.pdf",
        "verification_status": "VERIFIED_OFFICIAL",
        "verification_notes": "Official MoCLA PDF, Cap. 6 R.E. 2022, Principal Legislation. G.N. No. 461 of 24/6/2022.",
    },
    "Tanzania_Mainland_Civil_Procedure_Code_Cap_33_Revised_2023_oag_go_tz.pdf": {
        "document_id": "TZ-ML-004",
        "title": "Civil Procedure Code",
        "alternative_title": None,
        "document_type": "ACT",
        "category": "Civil Law and Judiciary",
        "jurisdiction": "TANZANIA",
        "chapter_number": "33",
        "publication_year": 1966,
        "edition": "Revised Edition 2023",
        "language": "EN",
        "legal_status": "CURRENT",
        "commencement_date": "1967-01-01",
        "repeal_date": None,
        "amendment_history": "Act No. 49 of 1966 and subsequent amendments listed in the document.",
        "parent_legislation": None,
        "official_source_name": "Office of the Attorney General (OAG)",
        "official_source_url": "https://www.oag.go.tz/uploads/documents/en-1767802697-THE%20CIVIL%20PROCEDURE%20CODE.pdf",
        "download_url": "https://www.oag.go.tz/uploads/documents/en-1767802697-THE%20CIVIL%20PROCEDURE%20CODE.pdf",
        "verification_status": "VERIFIED_OFFICIAL",
        "verification_notes": "Official OAG PDF, Cap. 33 R.E. 2023, Principal Legislation.",
    },
    "Tanzania_Mainland_Magistrates_Courts_Act_Cap_11_Revised_2023_osg_go_tz.pdf": {
        "document_id": "TZ-ML-005",
        "title": "Magistrates' Courts Act",
        "alternative_title": None,
        "document_type": "ACT",
        "category": "Civil Law and Judiciary",
        "jurisdiction": "TANZANIA",
        "chapter_number": "11",
        "publication_year": 1984,
        "edition": "Revised Edition 2023",
        "language": "EN",
        "legal_status": "CURRENT",
        "commencement_date": "1984-07-01",
        "repeal_date": None,
        "amendment_history": "Act No. 2 of 1984 and subsequent amendments listed in the document.",
        "parent_legislation": None,
        "official_source_name": "Office of the Solicitor General (OSG)",
        "official_source_url": "https://www.osg.go.tz/uploads/documents/sw-1785240806-CAP.%2011%20MAGISTRATES%20COURTS%20ACT,%20R.E%202023.pdf",
        "download_url": "https://www.osg.go.tz/uploads/documents/sw-1785240806-CAP.%2011%20MAGISTRATES%20COURTS%20ACT,%20R.E%202023.pdf",
        "verification_status": "VERIFIED_OFFICIAL",
        "verification_notes": "Official OSG PDF, Cap. 11 R.E. 2023, Principal Legislation.",
    },
    "Tanzania_Mainland_Appellate_Jurisdiction_Act_Cap_141_Revised_2023_nps.pdf": {
        "document_id": "TZ-ML-006",
        "title": "Appellate Jurisdiction Act",
        "alternative_title": None,
        "document_type": "ACT",
        "category": "Civil Law and Judiciary",
        "jurisdiction": "TANZANIA",
        "chapter_number": "141",
        "publication_year": 1979,
        "edition": "Revised Edition 2023",
        "language": "EN",
        "legal_status": "CURRENT",
        "commencement_date": "1979-09-01",
        "repeal_date": None,
        "amendment_history": "Act No. 15 of 1979 and subsequent amendments listed in the document.",
        "parent_legislation": None,
        "official_source_name": "National Prosecutions Service (NPS) / nps.go.tz",
        "official_source_url": "https://www.nps.go.tz/uploads/documents/sw-1751200966-The%20Appellate%20Jurisdiction%20Act.pdf",
        "download_url": "https://www.nps.go.tz/uploads/documents/sw-1751200966-The%20Appellate%20Jurisdiction%20Act.pdf",
        "verification_status": "VERIFIED_OFFICIAL",
        "verification_notes": "Official NPS PDF, Cap. 141 R.E. 2023, Principal Legislation. Governs appeals to the Court of Appeal.",
    },
    "Tanzania_Mainland_Judicature_Application_of_Laws_Act_Cap_358_Revised_2023_oagmis.pdf": {
        "document_id": "TZ-ML-007",
        "title": "Judicature and Application of Laws Act",
        "alternative_title": None,
        "document_type": "ACT",
        "category": "Civil Law and Judiciary",
        "jurisdiction": "TANZANIA",
        "chapter_number": "358",
        "publication_year": 1920,
        "edition": "Revised Edition 2023",
        "language": "EN",
        "legal_status": "CURRENT",
        "commencement_date": "1961-12-09",
        "repeal_date": None,
        "amendment_history": "Includes Indian Acts (Application) Act (R.L. 2) and Judicature and Application of Laws Act (R.L. 453).",
        "parent_legislation": None,
        "official_source_name": "Office of the Attorney General (OAG MIS)",
        "official_source_url": "https://oagmis.oag.go.tz/portal/acts/revised/462/download",
        "download_url": "https://oagmis.oag.go.tz/portal/acts/revised/462/download",
        "verification_status": "VERIFIED_OFFICIAL",
        "verification_notes": "Official OAG MIS PDF, Cap. 358 R.E. 2023, Principal Legislation.",
    },
    "Tanzania_Mainland_Basic_Rights_Duties_Enforcement_Act_Cap_3_Revised_2019_oag_go_tz.pdf": {
        "document_id": "TZ-ML-008",
        "title": "Basic Rights and Duties Enforcement Act",
        "alternative_title": None,
        "document_type": "ACT",
        "category": "Human Rights",
        "jurisdiction": "TANZANIA",
        "chapter_number": "3",
        "publication_year": 1994,
        "edition": "Revised Edition 2019 (revised up to 30 November 2019)",
        "language": "EN",
        "legal_status": "CURRENT",
        "commencement_date": "1995-01-27",
        "repeal_date": None,
        "amendment_history": "Act No. 33 of 1994.",
        "parent_legislation": None,
        "official_source_name": "Office of the Attorney General (OAG)",
        "official_source_url": "https://www.oag.go.tz/uploads/documents/en-1773127720-THE%20BASIC%20RIGHTS%20AND%20DUTIES%20ENFORCEMENT%20ACT.pdf",
        "download_url": "https://www.oag.go.tz/uploads/documents/en-1773127720-THE%20BASIC%20RIGHTS%20AND%20DUTIES%20ENFORCEMENT%20ACT.pdf",
        "verification_status": "VERIFIED_OFFICIAL",
        "verification_notes": "Official OAG PDF, Cap. 3 R.E. 2019, Principal Legislation. Enforces Articles 12-29 of the Constitution.",
    },
    "Tanzania_Mainland_Commission_Human_Rights_Good_Governance_Act_Cap_391_Revised_2023_nps.pdf": {
        "document_id": "TZ-ML-009",
        "title": "Commission for Human Rights and Good Governance Act",
        "alternative_title": None,
        "document_type": "ACT",
        "category": "Human Rights",
        "jurisdiction": "TANZANIA",
        "chapter_number": "391",
        "publication_year": 2001,
        "edition": "Revised Edition 2023",
        "language": "EN",
        "legal_status": "CURRENT",
        "commencement_date": "2001-05-09",
        "repeal_date": None,
        "amendment_history": "Act Nos. 7 of 2001; 16 of 2001; 19 of 2004; 8 of 2006; 11 of 2023.",
        "parent_legislation": None,
        "official_source_name": "National Prosecutions Service (NPS) / nps.go.tz",
        "official_source_url": "https://www.nps.go.tz/uploads/documents/sw-1751201588-The%20Commission%20for%20Human%20Rights%20and%20Good%20Governance%20Act.pdf",
        "download_url": "https://www.nps.go.tz/uploads/documents/sw-1751201588-The%20Commission%20for%20Human%20Rights%20and%20Good%20Governance%20Act.pdf",
        "verification_status": "VERIFIED_OFFICIAL",
        "verification_notes": "Official NPS PDF, Cap. 391 R.E. 2023, Principal Legislation. Implements Article 131 of the Constitution.",
    },
    "Tanzania_Mainland_Law_of_the_Child_Act_Cap_13_Revised_2023_oagmis.pdf": {
        "document_id": "TZ-ML-010",
        "title": "Law of the Child Act",
        "alternative_title": None,
        "document_type": "ACT",
        "category": "Human Rights",
        "jurisdiction": "TANZANIA",
        "chapter_number": "13",
        "publication_year": 2009,
        "edition": "Revised Edition 2023",
        "language": "EN",
        "legal_status": "CURRENT",
        "commencement_date": "2010-04-01",
        "repeal_date": None,
        "amendment_history": "Act No. 21 of 2009; Acts Nos. 4 of 2016; 9 of 2017; 1 of 2020; 13 of 2023.",
        "parent_legislation": None,
        "official_source_name": "Office of the Attorney General (OAG MIS)",
        "official_source_url": "https://oagmis.oag.go.tz/portal/acts/revised/118/download",
        "download_url": "https://oagmis.oag.go.tz/portal/acts/revised/118/download",
        "verification_status": "VERIFIED_OFFICIAL",
        "verification_notes": "Official OAG MIS PDF, Cap. 13 R.E. 2023, Principal Legislation.",
    },
    "Tanzania_Mainland_Persons_With_Disabilities_Act_Cap_183_Revised_2023_oagmis.pdf": {
        "document_id": "TZ-ML-011",
        "title": "Persons with Disabilities Act",
        "alternative_title": None,
        "document_type": "ACT",
        "category": "Human Rights",
        "jurisdiction": "TANZANIA",
        "chapter_number": "183",
        "publication_year": 2010,
        "edition": "Revised Edition 2023",
        "language": "EN",
        "legal_status": "CURRENT",
        "commencement_date": "2011-01-01",
        "repeal_date": None,
        "amendment_history": "Act No. 9 of 2010.",
        "parent_legislation": None,
        "official_source_name": "Office of the Attorney General (OAG MIS)",
        "official_source_url": "https://oagmis.oag.go.tz/portal/acts/revised/568/download",
        "download_url": "https://oagmis.oag.go.tz/portal/acts/revised/568/download",
        "verification_status": "VERIFIED_OFFICIAL",
        "verification_notes": "Official OAG MIS PDF, Cap. 183 R.E. 2023, Principal Legislation.",
    },
    "Tanzania_Mainland_Law_of_Marriage_Act_Cap_29_Revised_2023_oag_go_tz.pdf": {
        "document_id": "TZ-ML-012",
        "title": "Law of Marriage Act",
        "alternative_title": None,
        "document_type": "ACT",
        "category": "Family and Employment",
        "jurisdiction": "TANZANIA",
        "chapter_number": "29",
        "publication_year": 1971,
        "edition": "Revised Edition 2023",
        "language": "EN",
        "legal_status": "CURRENT",
        "commencement_date": "1971-05-01",
        "repeal_date": None,
        "amendment_history": "Act No. 5 of 1971 and subsequent amendments listed in the document.",
        "parent_legislation": None,
        "official_source_name": "Office of the Attorney General (OAG)",
        "official_source_url": "https://www.oag.go.tz/uploads/documents/en-1766494798-THE%20LAW%20OF%20MARRIAGE%20ACT.pdf",
        "download_url": "https://www.oag.go.tz/uploads/documents/en-1766494798-THE%20LAW%20OF%20MARRIAGE%20ACT.pdf",
        "verification_status": "VERIFIED_OFFICIAL",
        "verification_notes": "Official OAG PDF, Cap. 29 R.E. 2023, Principal Legislation.",
    },
    "Tanzania_Mainland_Land_Act_Cap_113_Revised_2023_oagmis.pdf": {
        "document_id": "TZ-ML-013",
        "title": "Land Act",
        "alternative_title": None,
        "document_type": "ACT",
        "category": "Land and Property",
        "jurisdiction": "TANZANIA",
        "chapter_number": "113",
        "publication_year": 1999,
        "edition": "Revised Edition 2023",
        "language": "EN",
        "legal_status": "CURRENT",
        "commencement_date": "2001-05-01",
        "repeal_date": None,
        "amendment_history": "Act No. 4 of 1999 and subsequent amendments listed in the document.",
        "parent_legislation": None,
        "official_source_name": "Office of the Attorney General (OAG MIS)",
        "official_source_url": "https://oagmis.oag.go.tz/portal/acts/revised/218/download",
        "download_url": "https://oagmis.oag.go.tz/portal/acts/revised/218/download",
        "verification_status": "VERIFIED_OFFICIAL",
        "verification_notes": "Official OAG MIS PDF, Cap. 113 R.E. 2023, Principal Legislation.",
    },
    "Tanzania_Mainland_Village_Land_Act_Cap_114_Revised_2023_oagmis.pdf": {
        "document_id": "TZ-ML-014",
        "title": "Village Land Act",
        "alternative_title": None,
        "document_type": "ACT",
        "category": "Land and Property",
        "jurisdiction": "TANZANIA",
        "chapter_number": "114",
        "publication_year": 1999,
        "edition": "Revised Edition 2023",
        "language": "EN",
        "legal_status": "CURRENT",
        "commencement_date": "2001-05-01",
        "repeal_date": None,
        "amendment_history": "Act No. 5 of 1999; Act No. 2 of 2010; G.N. No. 55 of 2001.",
        "parent_legislation": None,
        "official_source_name": "Office of the Attorney General (OAG MIS)",
        "official_source_url": "https://oagmis.oag.go.tz/portal/acts/revised/219/download",
        "download_url": "https://oagmis.oag.go.tz/portal/acts/revised/219/download",
        "verification_status": "VERIFIED_OFFICIAL",
        "verification_notes": "Official OAG MIS PDF, Cap. 114 R.E. 2023, Principal Legislation.",
    },
    "Tanzania_Mainland_Land_Registration_Act_Cap_334_Revised_2023_oagmis.pdf": {
        "document_id": "TZ-ML-015",
        "title": "Land Registration Act",
        "alternative_title": None,
        "document_type": "ACT",
        "category": "Land and Property",
        "jurisdiction": "TANZANIA",
        "chapter_number": "334",
        "publication_year": 1954,
        "edition": "Revised Edition 2023",
        "language": "EN",
        "legal_status": "CURRENT",
        "commencement_date": "1954-06-01",
        "repeal_date": None,
        "amendment_history": "Ordinances and Acts listed in the document (e.g. Ord. No. 22 of 1960; Acts Nos. 4 of 1963; 31 of 1997; 17 of 2008).",
        "parent_legislation": None,
        "official_source_name": "Office of the Attorney General (OAG MIS)",
        "official_source_url": "https://oagmis.oag.go.tz/portal/acts/revised/438/download",
        "download_url": "https://oagmis.oag.go.tz/portal/acts/revised/438/download",
        "verification_status": "VERIFIED_OFFICIAL",
        "verification_notes": "Official OAG MIS PDF, Cap. 334 R.E. 2023, Principal Legislation.",
    },
    "Tanzania_Mainland_Land_Disputes_Courts_Act_Cap_216_Revised_2025_lands_go_tz.pdf": {
        "document_id": "TZ-ML-016",
        "title": "Land Disputes Courts Act",
        "alternative_title": None,
        "document_type": "ACT",
        "category": "Land and Property",
        "jurisdiction": "TANZANIA",
        "chapter_number": "216",
        "publication_year": 2003,
        "edition": "Revised Edition 2025",
        "language": "EN",
        "legal_status": "CURRENT",
        "commencement_date": "2003-10-01",
        "repeal_date": None,
        "amendment_history": "Act No. 2 of 2010 and subsequent amendments.",
        "parent_legislation": None,
        "official_source_name": "Ministry of Lands / lands.go.tz",
        "official_source_url": "https://www.lands.go.tz/uploads/documents/sw-1768990698-CAP%20216%20THE%20LAND%20DISPUTES%20COURTS%20ACT%20R.E%202025.pdf",
        "download_url": "https://www.lands.go.tz/uploads/documents/sw-1768990698-CAP%20216%20THE%20LAND%20DISPUTES%20COURTS%20ACT%20R.E%202025.pdf",
        "verification_status": "VERIFIED_OFFICIAL",
        "verification_notes": "Official Ministry of Lands PDF, Cap. 216 R.E. 2025, Principal Legislation.",
    },
    "Tanzania_Mainland_Employment_Labour_Relations_Act_Cap_366_Revised_2023_oagmis.pdf": {
        "document_id": "TZ-ML-017",
        "title": "Employment and Labour Relations Act",
        "alternative_title": None,
        "document_type": "ACT",
        "category": "Family and Employment",
        "jurisdiction": "TANZANIA",
        "chapter_number": "366",
        "publication_year": 2004,
        "edition": "Revised Edition 2023",
        "language": "EN",
        "legal_status": "CURRENT",
        "commencement_date": "2006-12-20",
        "repeal_date": None,
        "amendment_history": "Act No. 6 of 2004 and subsequent amendments listed in the document.",
        "parent_legislation": None,
        "official_source_name": "Office of the Attorney General (OAG MIS)",
        "official_source_url": "https://oagmis.oag.go.tz/portal/acts/revised/570/download",
        "download_url": "https://oagmis.oag.go.tz/portal/acts/revised/570/download",
        "verification_status": "VERIFIED_OFFICIAL",
        "verification_notes": "Official OAG MIS PDF, Cap. 366 R.E. 2023, Principal Legislation.",
    },
    "Tanzania_Mainland_Companies_Act_Cap_212_Revised_2023_brela_go_tz.pdf": {
        "document_id": "TZ-ML-018",
        "title": "Companies Act",
        "alternative_title": None,
        "document_type": "ACT",
        "category": "Commercial and Financial Law",
        "jurisdiction": "TANZANIA",
        "chapter_number": "212",
        "publication_year": 2002,
        "edition": "Revised Edition 2023",
        "language": "EN",
        "legal_status": "CURRENT",
        "commencement_date": "2002-03-01",
        "repeal_date": None,
        "amendment_history": "Act No. 12 of 2002 and subsequent amendments listed in the document.",
        "parent_legislation": None,
        "official_source_name": "Business Registrations and Licensing Agency (BRELA) / brela.go.tz",
        "official_source_url": "https://www.brela.go.tz/uploads/documents/sw-1758107576-THE%20COMPANIES%20ACT,%20REVISED%20EDITION,%202023.pdf",
        "download_url": "https://www.brela.go.tz/uploads/documents/sw-1758107576-THE%20COMPANIES%20ACT,%20REVISED%20EDITION,%202023.pdf",
        "verification_status": "VERIFIED_OFFICIAL",
        "verification_notes": "Official BRELA PDF, Cap. 212 R.E. 2023, Principal Legislation.",
    },
    "Tanzania_Mainland_Law_of_Contract_Act_Cap_345_Revised_2023_oagmis.pdf": {
        "document_id": "TZ-ML-019",
        "title": "Law of Contract Act",
        "alternative_title": None,
        "document_type": "ACT",
        "category": "Commercial and Financial Law",
        "jurisdiction": "TANZANIA",
        "chapter_number": "345",
        "publication_year": 1961,
        "edition": "Revised Edition 2023",
        "language": "EN",
        "legal_status": "CURRENT",
        "commencement_date": "1961-03-03",
        "repeal_date": None,
        "amendment_history": "Ordinance No. 1 of 1961; Acts Nos. 55 of 1963; 13 of 2015.",
        "parent_legislation": None,
        "official_source_name": "Office of the Attorney General (OAG MIS)",
        "official_source_url": "https://oagmis.oag.go.tz/portal/acts/revised/448/download",
        "download_url": "https://oagmis.oag.go.tz/portal/acts/revised/448/download",
        "verification_status": "VERIFIED_OFFICIAL",
        "verification_notes": "Official OAG MIS PDF, Cap. 345 R.E. 2023, Principal Legislation.",
    },
    "Tanzania_Mainland_Sale_of_Goods_Act_Cap_214_Revised_2023_oagmis.pdf": {
        "document_id": "TZ-ML-020",
        "title": "Sale of Goods Act",
        "alternative_title": None,
        "document_type": "ACT",
        "category": "Commercial and Financial Law",
        "jurisdiction": "TANZANIA",
        "chapter_number": "214",
        "publication_year": 1931,
        "edition": "Revised Edition 2023",
        "language": "EN",
        "legal_status": "CURRENT",
        "commencement_date": None,
        "repeal_date": None,
        "amendment_history": "Ordinance No. 18 of 1931; Act No. 55 of 1963.",
        "parent_legislation": None,
        "official_source_name": "Office of the Attorney General (OAG MIS)",
        "official_source_url": "https://oagmis.oag.go.tz/portal/acts/revised/318/download",
        "download_url": "https://oagmis.oag.go.tz/portal/acts/revised/318/download",
        "verification_status": "VERIFIED_OFFICIAL",
        "verification_notes": "Official OAG MIS PDF, Cap. 214 R.E. 2023, Principal Legislation.",
    },
    "Tanzania_Mainland_Tax_Administration_Act_Cap_438_Revised_2023_oagmis.pdf": {
        "document_id": "TZ-ML-021",
        "title": "Tax Administration Act",
        "alternative_title": None,
        "document_type": "ACT",
        "category": "Commercial and Financial Law",
        "jurisdiction": "TANZANIA",
        "chapter_number": "438",
        "publication_year": 2015,
        "edition": "Revised Edition 2023",
        "language": "EN",
        "legal_status": "CURRENT",
        "commencement_date": "2015-08-01",
        "repeal_date": None,
        "amendment_history": "Act No. 10 of 2015 and subsequent amendments listed in the document.",
        "parent_legislation": None,
        "official_source_name": "Office of the Attorney General (OAG MIS)",
        "official_source_url": "https://oagmis.oag.go.tz/portal/acts/revised/538/download",
        "download_url": "https://oagmis.oag.go.tz/portal/acts/revised/538/download",
        "verification_status": "VERIFIED_OFFICIAL",
        "verification_notes": "Official OAG MIS PDF, Cap. 438 R.E. 2023, Principal Legislation.",
    },
    "Tanzania_Mainland_Banking_Financial_Institutions_Act_Cap_342_Revised_2023_oagmis.pdf": {
        "document_id": "TZ-ML-022",
        "title": "Banking and Financial Institutions Act",
        "alternative_title": None,
        "document_type": "ACT",
        "category": "Commercial and Financial Law",
        "jurisdiction": "TANZANIA",
        "chapter_number": "342",
        "publication_year": 2006,
        "edition": "Revised Edition 2023",
        "language": "EN",
        "legal_status": "CURRENT",
        "commencement_date": "2006-07-07",
        "repeal_date": None,
        "amendment_history": "Act No. 5 of 2006 and subsequent amendments listed in the document.",
        "parent_legislation": None,
        "official_source_name": "Office of the Attorney General (OAG MIS)",
        "official_source_url": "https://oagmis.oag.go.tz/portal/acts/revised/445/download",
        "download_url": "https://oagmis.oag.go.tz/portal/acts/revised/445/download",
        "verification_status": "VERIFIED_OFFICIAL",
        "verification_notes": "Official OAG MIS PDF, Cap. 342 R.E. 2023, Principal Legislation.",
    },
    "Tanzania_Mainland_Fair_Competition_Act_Cap_285_Revised_2023_oagmis.pdf": {
        "document_id": "TZ-ML-023",
        "title": "Fair Competition Act",
        "alternative_title": None,
        "document_type": "ACT",
        "category": "Commercial and Financial Law",
        "jurisdiction": "TANZANIA",
        "chapter_number": "285",
        "publication_year": 2003,
        "edition": "Revised Edition 2023",
        "language": "EN",
        "legal_status": "CURRENT",
        "commencement_date": "2004-05-12",
        "repeal_date": None,
        "amendment_history": "Act No. 8 of 2003 and subsequent amendments listed in the document.",
        "parent_legislation": None,
        "official_source_name": "Office of the Attorney General (OAG MIS)",
        "official_source_url": "https://oagmis.oag.go.tz/portal/acts/revised/389/download",
        "download_url": "https://oagmis.oag.go.tz/portal/acts/revised/389/download",
        "verification_status": "VERIFIED_OFFICIAL",
        "verification_notes": "Official OAG MIS PDF, Cap. 285 R.E. 2023, Principal Legislation.",
    },
    "Tanzania_Mainland_Electronic_Postal_Communications_Act_Cap_306_Revised_2022_oag_go_tz.pdf": {
        "document_id": "TZ-ML-024",
        "title": "Electronic and Postal Communications Act",
        "alternative_title": None,
        "document_type": "ACT",
        "category": "Digital and Technology Law",
        "jurisdiction": "TANZANIA",
        "chapter_number": "306",
        "publication_year": 2010,
        "edition": "Revised Edition 2022 (revised up to 15 June 2022)",
        "language": "EN",
        "legal_status": "CURRENT",
        "commencement_date": "2010-06-08",
        "repeal_date": None,
        "amendment_history": "Act No. 3 of 2010 and subsequent amendments listed in the document.",
        "parent_legislation": None,
        "official_source_name": "Office of the Attorney General (OAG)",
        "official_source_url": "https://www.oag.go.tz/uploads/documents/en-1766487234-THE%20ELECTRONIC%20AND%20POSTAL%20COMMUNICATIONS%20ACT%20R%20E%202022.pdf",
        "download_url": "https://www.oag.go.tz/uploads/documents/en-1766487234-THE%20ELECTRONIC%20AND%20POSTAL%20COMMUNICATIONS%20ACT%20R%20E%202022.pdf",
        "verification_status": "VERIFIED_OFFICIAL",
        "verification_notes": "Official OAG PDF, Cap. 306 R.E. 2022, Principal Legislation. G.N. No. 461 of 24/6/2022.",
    },
    "Tanzania_Mainland_Personal_Data_Protection_Act_2022_Cap_44_pdpc_go_tz.pdf": {
        "document_id": "TZ-ML-025",
        "title": "Personal Data Protection Act",
        "alternative_title": None,
        "document_type": "ACT",
        "category": "Digital and Technology Law",
        "jurisdiction": "TANZANIA",
        "chapter_number": "44",
        "publication_year": 2022,
        "edition": None,
        "language": "EN",
        "legal_status": "CURRENT",
        "commencement_date": "2023-05-01",
        "repeal_date": None,
        "amendment_history": "Act No. 11 of 2022.",
        "parent_legislation": None,
        "official_source_name": "Personal Data Protection Commission (PDPC) / pdpc.go.tz",
        "official_source_url": "https://pdpc.go.tz/documents/3/PERSONAL_DATA_PROTECTION_ACT_2022.pdf",
        "download_url": "https://pdpc.go.tz/documents/3/PERSONAL_DATA_PROTECTION_ACT_2022.pdf",
        "verification_status": "VERIFIED_OFFICIAL",
        "verification_notes": "Official PDPC PDF, Cap. 44, English version. Government Notice No. 395B of 13/6/2023.",
    },
    "Tanzania_Mainland_Prevention_of_Terrorism_Act_Cap_19_Revised_2023_nps.pdf": {
        "document_id": "TZ-ML-026",
        "title": "Prevention of Terrorism Act",
        "alternative_title": None,
        "document_type": "ACT",
        "category": "Criminal Law",
        "jurisdiction": "TANZANIA",
        "chapter_number": "19",
        "publication_year": 2002,
        "edition": "Revised Edition 2023",
        "language": "EN",
        "legal_status": "CURRENT",
        "commencement_date": "2003-06-15",
        "repeal_date": None,
        "amendment_history": "Act No. 21 of 2002 and subsequent amendments listed in the document.",
        "parent_legislation": None,
        "official_source_name": "National Prosecutions Service (NPS) / nps.go.tz",
        "official_source_url": "https://www.nps.go.tz/uploads/documents/sw-1751370298-THE%20PREVENTION%20OF%20TERRORISM%20ACT.pdf",
        "download_url": "https://www.nps.go.tz/uploads/documents/sw-1751370298-THE%20PREVENTION%20OF%20TERRORISM%20ACT.pdf",
        "verification_status": "VERIFIED_OFFICIAL",
        "verification_notes": "Official NPS PDF, Cap. 19 R.E. 2023, Principal Legislation.",
    },
    "Tanzania_Mainland_Anti_Money_Laundering_Act_Cap_423_Revised_2023_oagmis.pdf": {
        "document_id": "TZ-ML-027",
        "title": "Anti-Money Laundering Act",
        "alternative_title": None,
        "document_type": "ACT",
        "category": "Criminal Law",
        "jurisdiction": "TANZANIA",
        "chapter_number": "423",
        "publication_year": 2006,
        "edition": "Revised Edition 2023",
        "language": "EN",
        "legal_status": "CURRENT",
        "commencement_date": "2007-07-01",
        "repeal_date": None,
        "amendment_history": "Act No. 6 of 2006 and subsequent amendments listed in the document.",
        "parent_legislation": None,
        "official_source_name": "Office of the Attorney General (OAG MIS)",
        "official_source_url": "https://oagmis.oag.go.tz/portal/acts/revised/523/download",
        "download_url": "https://oagmis.oag.go.tz/portal/acts/revised/523/download",
        "verification_status": "VERIFIED_OFFICIAL",
        "verification_notes": "Official OAG MIS PDF, Cap. 423 R.E. 2023, Principal Legislation.",
    },
    "Tanzania_Mainland_Drug_Control_Enforcement_Act_Cap_95_Revised_2023_oagmis.pdf": {
        "document_id": "TZ-ML-028",
        "title": "Drug Control and Enforcement Act",
        "alternative_title": None,
        "document_type": "ACT",
        "category": "Criminal Law",
        "jurisdiction": "TANZANIA",
        "chapter_number": "95",
        "publication_year": 2015,
        "edition": "Revised Edition 2023",
        "language": "EN",
        "legal_status": "CURRENT",
        "commencement_date": "2015-09-15",
        "repeal_date": None,
        "amendment_history": "Act No. 5 of 2015; Act No. 15 of 2017; Act No. 9 of 2021; Act No. 7 of 2022; G.N. No. 137 of 2018.",
        "parent_legislation": None,
        "official_source_name": "Office of the Attorney General (OAG MIS)",
        "official_source_url": "https://oagmis.oag.go.tz/portal/acts/revised/200/download",
        "download_url": "https://oagmis.oag.go.tz/portal/acts/revised/200/download",
        "verification_status": "VERIFIED_OFFICIAL",
        "verification_notes": "Official OAG MIS PDF, Cap. 95 R.E. 2023, Principal Legislation.",
    },
}

# Required metadata fields for publishing (per backend app/models/constants.py)
REQUIRED_METADATA = ("title", "year", "jurisdiction", "status", "source_authority")


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def validate_pdf(path: Path) -> dict:
    result = {
        "exists": False,
        "non_empty": False,
        "readable_pdf": False,
        "pages": 0,
        "extractable_text": False,
        "first_page_chars": 0,
        "likely_scanned": True,
        "error": None,
    }
    if not path.exists():
        result["error"] = "file not found"
        return result
    result["exists"] = True
    size = path.stat().st_size
    result["size_bytes"] = size
    if size == 0:
        result["error"] = "empty file"
        return result
    result["non_empty"] = True
    try:
        reader = PdfReader(str(path))
        result["readable_pdf"] = True
        result["pages"] = len(reader.pages)
        total_chars = 0
        for page in reader.pages:
            try:
                total_chars += len(page.extract_text() or "")
            except Exception:
                pass
        result["extractable_text"] = total_chars > 200
        if reader.pages:
            result["first_page_chars"] = len((reader.pages[0].extract_text() or ""))
        # heuristic: scanned if almost no extractable text across many pages
        if result["pages"] > 0 and total_chars / result["pages"] < 80:
            result["likely_scanned"] = True
        else:
            result["likely_scanned"] = False
    except Exception as exc:  # noqa: BLE001
        result["readable_pdf"] = False
        result["error"] = str(exc)
    return result


def main():
    CATALOG.mkdir(parents=True, exist_ok=True)

    # Discover all PDFs
    pdfs = sorted(RAW.glob("**/*.pdf"))
    if not pdfs:
        print("No PDFs found under legal_documents/raw/")
        sys.exit(1)

    # Validate + checksum
    entries = []
    seen_sha = {}  # sha256 -> first filename
    for path in pdfs:
        rel = path.relative_to(ROOT)
        fname = path.name
        meta = META.get(fname, {})
        validation = validate_pdf(path)
        digest = sha256_of(path) if validation["non_empty"] else None

        duplicate_of = None
        if digest:
            if digest in seen_sha:
                duplicate_of = seen_sha[digest]
            else:
                seen_sha[digest] = fname

        # Determine verification level
        vstatus = meta.get("verification_status", "NEEDS_REVIEW")
        if not validation["readable_pdf"] or not validation["extractable_text"]:
            vstatus = "FAILED_VALIDATION"

        entry = {
            "document_id": meta.get("document_id"),
            "title": meta.get("title"),
            "alternative_title": meta.get("alternative_title"),
            "document_type": meta.get("document_type"),
            "category": meta.get("category"),
            "jurisdiction": meta.get("jurisdiction"),
            "chapter_number": meta.get("chapter_number"),
            "publication_year": meta.get("publication_year"),
            "edition": meta.get("edition"),
            "language": meta.get("language"),
            "legal_status": meta.get("legal_status"),
            "commencement_date": meta.get("commencement_date"),
            "repeal_date": meta.get("repeal_date"),
            "amendment_history": meta.get("amendment_history"),
            "parent_legislation": meta.get("parent_legislation"),
            "official_source_name": meta.get("official_source_name"),
            "official_source_url": meta.get("official_source_url"),
            "download_url": meta.get("download_url"),
            "original_filename": fname,
            "local_filename": str(rel),
            "file_format": path.suffix.lower().lstrip("."),
            "file_size": validation.get("size_bytes"),
            "download_date": date.today().isoformat(),
            "verification_status": vstatus,
            "verification_notes": meta.get("verification_notes"),
            "checksum_sha256": digest,
            "validation": {
                "exists": validation["exists"],
                "non_empty": validation["non_empty"],
                "readable_pdf": validation["readable_pdf"],
                "pages": validation["pages"],
                "extractable_text": validation["extractable_text"],
                "first_page_chars": validation["first_page_chars"],
                "likely_scanned": validation["likely_scanned"],
                "error": validation["error"],
            },
            "duplicate_of": duplicate_of,
        }
        entries.append(entry)

    # Sort by jurisdiction then title
    entries.sort(key=lambda e: (e["jurisdiction"] or "", e["title"] or ""))

    # Write JSON
    catalogue = {
        "generated_on": date.today().isoformat(),
        "total_documents": len(entries),
        "documents": entries,
    }
    json_path = CATALOG / "legal_documents.json"
    json_path.write_text(json.dumps(catalogue, indent=2, ensure_ascii=False), encoding="utf-8")

    # Write CSV
    csv_path = CATALOG / "legal_documents.csv"
    flat_fields = [
        "document_id", "title", "alternative_title", "document_type", "category",
        "jurisdiction", "chapter_number", "publication_year", "edition", "language",
        "legal_status", "commencement_date", "repeal_date", "parent_legislation",
        "official_source_name", "official_source_url", "download_url",
        "original_filename", "local_filename", "file_format", "file_size",
        "download_date", "verification_status", "verification_notes",
        "checksum_sha256", "duplicate_of",
        "validation_exists", "validation_non_empty", "validation_readable_pdf",
        "validation_pages", "validation_extractable_text",
        "validation_first_page_chars", "validation_likely_scanned", "validation_error",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=flat_fields, extrasaction="ignore")
        writer.writeheader()
        for e in entries:
            row = {k: e.get(k) for k in flat_fields if k in e}
            v = e.get("validation", {})
            row["validation_exists"] = v.get("exists")
            row["validation_non_empty"] = v.get("non_empty")
            row["validation_readable_pdf"] = v.get("readable_pdf")
            row["validation_pages"] = v.get("pages")
            row["validation_extractable_text"] = v.get("extractable_text")
            row["validation_first_page_chars"] = v.get("first_page_chars")
            row["validation_likely_scanned"] = v.get("likely_scanned")
            row["validation_error"] = v.get("error")
            writer.writerow(row)

    # Summary
    statuses = {}
    jurisdictions = {}
    for e in entries:
        statuses[e["legal_status"]] = statuses.get(e["legal_status"], 0) + 1
        jurisdictions[e["jurisdiction"]] = jurisdictions.get(e["jurisdiction"], 0) + 1
    failed = [e for e in entries if e["verification_status"] == "FAILED_VALIDATION"]
    scanned = [e for e in entries if e["validation"]["likely_scanned"]]
    dupes = [e for e in entries if e["duplicate_of"]]

    print(f"Catalogued {len(entries)} documents -> {json_path} and {csv_path}")
    print(f"By legal status: {statuses}")
    print(f"By jurisdiction: {jurisdictions}")
    print(f"Failed validation: {len(failed)}")
    print(f"Likely scanned (needs OCR): {len(scanned)}")
    print(f"Duplicates detected: {len(dupes)}")
    for e in failed:
        print(f"  FAILED: {e['local_filename']} -> {e['validation']['error']}")
    for e in scanned:
        print(f"  SCANNED: {e['local_filename']}")
    for e in dupes:
        print(f"  DUPLICATE: {e['local_filename']} == {e['duplicate_of']}")

    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())

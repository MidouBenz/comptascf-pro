# Dossier chart and reference dictionary

> Historical review at a722976. For the corrective build and its current rules see [Phase 2B.4.1](../phase2b4_1/PROSPECTIVE_CHART_POLICY.md).

The reference version SCF-03/2009-phase2a.1 records the review in Phase 2A [01](../phase2a/01_EXECUTIVE_AUDIT.md), [02](../phase2a/02_REGULATORY_SOURCES.md) and [03](../phase2a/03_CHART_OF_ACCOUNTS_AUDIT.csv). SCF-03 is the Order of 26 July 2008, JO 19 of 25 March 2009, printed pp 39–65. Its inherited issue SHA-256 is cba3309e8731b9a5812106a33470bf22e7d5e74a86e4d8fea9ed7b60ede1aaac. No new primary PDF was supplied for this run. English summaries of absent families follow 01. The published framework is subject to specific provisions. Current amendments, sector applicability and translations need professional verification.

## How to read the inventories

Read codes as text. SCF_REFERENCE_CHART_INVENTORY covers all 70 two-digit slots in classes 1–7, all longer seed records, and the conflicting comparison code 103. It does not attempt a transcription of every optional child in the printed list. Of 61 named families, 47 occur in the seed. Eight slots are available (14, 19, 24, 25, 55–57, 79), and 71 remains unlisted. Ancillary classes 0/8/9 are outside this application. For 218 and 445 a longer code acts as a group. Of 154 seed records, 49 are summaries and 105 detail. Ninety longer records match the proposed nomenclature and 17 are local subdivisions.

|Printed basis|Absent named families, short meanings from Phase 2A|
|---|---|
|A39–41|17 participation debt, 18 liaison|
|A39,41–42|22 concessions, 29 impairment of class 2 assets|
|A39,42|33 goods in progress, 34 services in progress, 36 recovered stock, 37 outside stock|
|A39,42–43|47 suspense|
|A40,43|52 derivatives, 54 advances/accreditives, 59 impairment of class 5 financial assets|
|A40,43–45|67 extraordinary expenses, 77 extraordinary income|

LEGACY_ACCOUNT_COMPARISON carries each original label and parent, current engine routing, published scope or local status, review, source, disposition and count of validated synthetic demo lines. Blank parent indicates a root. Default activity describes initial seeding only. No real dossier usage was inferred. The reference CSV has no write path. No account or mapping is activated from it.

## Version boundaries

The application retains the unique company/code and AUTOINCREMENT account ID. Within the source database the stable observation key is company ID, account ID, audit event ID. chart_policy.history reads original before/after JSON and operation IDs even for deleted records. chart_policy.observe produces an immutable dated review projection, binding the reference ID, dossier ID, company creation operation where recorded, audit revision, explicit interval, exact labels, code, parent, class, side, kind and flags. The key hashes this ordered content. resolve checks interval, company and key. compare rejects overlapping windows and flags changed meanings including same-code replacements. These review windows do not establish the actual historical dates of a master.

Keep source identity with the projection. When a creation event is missing, portable lineage is unknown. A copy sharing historical identifiers needs a separately verified generation. No v7 master revision is silently backfilled. SCFD freezes masters and rechecks the current exact seed definition and its parent chain. Persistent approvals, classification versions, supersession and effective accounting schedules remain gated by [the v9 decision](SCHEMA_V9_AND_PERIOD_DEPENDENCIES.md). A technically valid hierarchy provides no statement classification decision.

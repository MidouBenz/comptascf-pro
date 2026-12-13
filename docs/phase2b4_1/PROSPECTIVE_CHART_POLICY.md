# Preparing a prospective SCF chart

Version `SCF-03/2009-phase2a.2` covers the reviewed two-digit framework, the historical seed and comparison code 103. Treat codes as text. Use [the reference dictionary](REFERENCE_CHART_COMPLETION.csv) to inspect the evidence before selecting a proposal. No dossier is opened by this service.

|Population|Treatment|
|---|---|
|61 named two-digit families|47 seeded and 14 previously absent. All structural. Published family names are distinguishable from pending interpretation of particular transactions.|
|8 available slots and 71 unlisted|Visible and unassigned. Selection refused.|
|91 proposed longer codes including 103|Published optional codes. Preserve 218 and 445 as groups. Determine entity applicability separately.|
|17 local extensions|Visible for review. Their use in the v7 fixture confers no official designation.|
|178 unique records in total|56 groups and 57 detail candidates available for preparation. 56 rows pending review and 9 unassigned. All 178 blocked for activation.|

The 154 historical seed rows remain 49 summaries and 105 detail accounts. The v7 posting column describes previous application behavior subject to active status, hierarchy, fiscal and party checks. Only aligned existing detail definitions with a clear ancestor chain can be proposed as details. No definition grants posting authority. Review of a parent can also hold an otherwise aligned child. The selection screen is deliberately conservative.

## Evidence for all previously missing families

The [Phase 2A reconciliation](../phase2a/01_EXECUTIVE_AUDIT.md) gives these short English descriptions and printed pages. Each row is selectable as a summary only, without a newly invented label translation or child.

|Family|Scope|SCF-03 pages|
|---|---|---|
|17, 18|Participation debt and liaison|39–41|
|22, 29|Concessions and class 2 impairment|39, 41–42|
|33, 34, 36, 37|Goods in progress, services in progress, recovered stock and outside stock|39, 42|
|47|Suspense|39, 42–43|
|52, 54, 59|Derivatives, advances/accreditives and class 5 impairment|40, 43|
|67, 77|Extraordinary expenses and income|40, 43–45|

The version relies on the [source register](../phase2a/02_REGULATORY_SOURCES.md), [seed audit](../phase2a/03_CHART_OF_ACCOUNTS_AUDIT.csv), [balance sheet](../phase2a/04_BALANCE_SHEET_AUDIT.md) and [income statement review](../phase2a/05_INCOME_STATEMENT_AUDIT.md). The inherited French JO 19 of 25 March 2009 has SHA-256 `cba3309e8731b9a5812106a33470bf22e7d5e74a86e4d8fea9ed7b60ede1aaac`. No fresh Gazette verification was performed. No claim of an exhaustive list of all optional children. No sector-specific application is inferred. Confirm current law, simplified eligibility, group versus individual scope, financial institutions, concessions and any special provisions. Review actual exceptional events for 67 and 77. Size alone is insufficient.

## Controlled selection

```python
from app.reference_chart import VERSION, dictionary, prepare_template

pending = [row for row in dictionary() if row.preparation == "pending review"]
proposal = prepare_template(VERSION, ["18", "51", "512"])
print(proposal.source_digest, [(row.code, row.structure) for row in proposal.selections])
```

The fixed catalog has a pinned, LF-normalized SHA-256. Reject changed data, an obsolete version, duplicate or unknown codes, ambiguous definitions, unassigned slots and selections without the explicitly required parent. The immutable proposal contains no database handle, execution option or authority. Keep its version and digest with the review. No automatic ancestor insertion, seed edits or master activation.

## Transition register

[68 pending decisions](HISTORICAL_SEMANTIC_TRANSITIONS.csv) cover held definitions and additional unseeded review subjects. E and L denote entry and line IDs in the unchanged demo company and year. Signed integer centimes are debit positive. Summary rows include matching descendants, so rows must never be added across levels. For real dossiers usage remains unknown. An authorized reviewer would first inventory scoped immutable entry, party, reversal, closing and audit evidence. Obtain dated supporting documents and a signed old-to-new bridge for each proposed change. Keep old IDs, history, labels and statement results. Allocate a new identity for a changed meaning only after approval.

Keep 104 as Share Premium in the original seed. Resolve 103/104/106 aggregation, 109 sign, 44 exceptions, 48 overlaps, 502 and 519 classification independently. No automatic transfers or balance redistribution. HOLD.specific in the Phase 2A proposed mapping is a review lead only.

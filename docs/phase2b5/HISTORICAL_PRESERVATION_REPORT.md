# Preservation evidence | approved baseline only

The Linux suite exercised tests/test_phase2b3_event_journal.py::test_financial_history for both demo and WAL history. A separate temporary fixture check used Database(explicit temporary path).ensure_initial_data, inspected raw rows, then the existing candidate.prepare, enrollment, authentication, RBAC and two-signature journal.upgrade path with disposable keys. Reopened read-only, compared every original table's rowid and values in rowid order, and independently aggregated validated line centimes before and after. No v9 conversion was attempted.

|Metric (DZD)|Expected|v7|SCFD|Each difference (centimes)|
|---|---:|---:|---:|---:|
|Opening debit|2,200,000.00|2,200,000.00|2,200,000.00|0|
|Opening credit|2,200,000.00|2,200,000.00|2,200,000.00|0|
|Movement debit|4,307,000.00|4,307,000.00|4,307,000.00|0|
|Movement credit|4,307,000.00|4,307,000.00|4,307,000.00|0|
|Closing debit|4,069,000.00|4,069,000.00|4,069,000.00|0|
|Closing credit|4,069,000.00|4,069,000.00|4,069,000.00|0|
|Assets|3,321,200.00|3,321,200.00|3,321,200.00|0|
|Liabilities and equity|3,321,200.00|3,321,200.00|3,321,200.00|0|
|Net income|202,200.00|202,200.00|202,200.00|0|

Classify opening by journal type, split signed account nets by side for closing, take negative net of classes 6/7 as income. For this fixture only, assets sum 2183/300/411/44562/44566/512/530 and claims equal income less debit-positive net of 101/106/401/421/431/442/4457. This checks continuity for known positions. It cannot establish statement completeness.

All 16 original tables including sqlite_sequence matched. The untouched demo has exactly 13 entries, 38 lines, 232 audit events and zero non-NULL actors. Exclude later synthetic postings and the separate nonempty import/reversal/closing fixture. The 109 original definitions matched SHA-256 `4b9a06c2ba1d6aceaabd71c11968d5b3bd582b7eba5cc0b447b8b936102c7ee2` in each, using original trigger SQL ordered by name, joined with LF without trailing LF and encoded UTF-8. Exclude candidate guards by the approved original name set.

## Observed synthetic inventories

candidate.digest of all (type,name,tbl_name,sql) rows from sqlite_schema ordered by type,name, including autoindexes and NULL SQL. Counts in order are tables, indexes, views, triggers. These are exact fixture fingerprints. Refuse a variant until reviewed even if schema.inspect_schema can tokenize equivalent non-trigger definitions.

|File|Counts|SHA-256|
|---|---|---|
|v7|16 / 25 / 1 / 109|cac04f13237f1124771c195f4f75f50b96ec44fa0dc5890f5bd0342428bf1a91|
|8-SCFD A|27 / 40 / 1 / 189|c3ab72b1c64b2b3470d65b10cd2d875f2422002db2cde697bf14a01a269544a3|
|SCFD B|1 / 1 / 0 / 3|e40828097ae6194c7456adac5501ca386c373ba26e3827baf7254f88c191ead3|

SCFD A adds 80 protections relative to production (179 SCFC triggers then ten further triggers with seven freeze predicate changes). B guards are separate. journal_store.verify returned no pending operation in the additional check. This was local verification. The suite separately covers signed cuts and restart. No independent production witness is deployed.

T15 must repeat both fixtures across the **proposed** cut, preserving original schema objects except the three declared candidate substitutions, every predecessor row and sequence, audit JSON and NULLs, links, prefixes, receipts and financial values. For typed comparisons use candidate_schema.digest_rows exactly — sorted table names, rowid then columns ordered by rowid, type name, colon, eight-byte big-endian length, bytes (float as big-endian double, remaining nonbinary values as UTF-8 str), row: and end: markers. Compare retained prefixes of growing operations/events separately. Never count newly committed operations as original history.

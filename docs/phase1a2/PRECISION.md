# Phase 1A.2 monetary compatibility

ISS-010 remains open. Posting compares integer centimes, and reports compute Decimal DZD from each stored line. Report methods and Excel voucher previews retain their keys and now return Decimal amounts. Journal and Excel inputs accept trailing zeros and reject fractional centimes. Explicit half-up rounding is available in the utility only.

| Boundary | Current behavior | Phase 1A.3 requirement |
| --- | --- | --- |
| SQLite storage | Four REAL columns hold DZD. They are `entries.total_debit`, `entries.total_credit`, `entry_lines.debit` and `entry_lines.credit`. New writes check that each amount and header total survives conversion to float and back via its shortest decimal spelling. Existing data may already have lost centimes. Direct SQL can bypass application validation. | Migrate all four to signed INTEGER centimes in a versioned transaction. Flag ambiguous, sub-centime, out-of-range or inconsistent records for reconciliation. Verify line sums against both header totals, alongside row counts, IDs, foreign keys and existing integrity guards. |
| Queries and database API | Reports fetch individual lines. The engine's SQL aggregates count entries and drafts. There is no monetary SQL SUM in the application. `get_entry` and `get_entries` still expose SQLite floats to the register and editor. | Replace REAL bindings and reads together, and explicitly convert stored centimes to DZD at public read boundaries. Account for aggregate overflow if introducing SQLite integer SUM. |
| External and presentation interfaces | Legacy Python floats and openpyxl numeric cells carry only their available decimal spelling. XLSX numeric output is limited by spreadsheet precision. PDF and UI accept Decimal for formatting. The dashboard converts a ratio to float for Qt pixel geometry. | Use Decimal or centimes for monetary callers. Define a lossless exchange representation for amounts beyond spreadsheet numeric precision and verify export/reimport. Keep chart coordinates display-only. |

Verification uses synthetic databases. The demo yields net income of **202,200.00 DZD** and assets and liabilities plus equity of **3,321,200.00 DZD** each.

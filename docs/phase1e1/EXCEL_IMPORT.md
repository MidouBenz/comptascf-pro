# Excel imports · Phase 1E.1

## Before importing

New databases use schema v6. For an existing database, close the application and run
`python -m app.migrate "PATH_TO_ISOLATED_COPY"` on an isolated copy only. The migrator
verifies a backup, retains targets 1–5 and adds import history without backfilling it.
Startup refuses older or newer versions. Backup verification accepts v4–v6. Restore
requires a verified v6 backup pair, so migrate a separate copy of older data first.

Use one unmerged worksheet with the template headers or their supported aliases.
Blank rows are ignored. The first populated row supplies the headers. Extra, duplicate
or missing required headers and data outside named columns are errors. Replace all
formulas and Excel errors with verified literal values. Cached results can be stale
or absent and are never used. Numeric amounts use the stored XML decimal spelling.
Use text for large exact amounts and codes with leading zeros. Excel may already
have lost precision before saving.

- Accounts need a code and at least one label. A parent may appear later in the
  same file. Missing parents, cycles and repeated codes are errors.
- Third parties need a code, name and explicit active detail account. Account and
  third-party templates update existing company records by code. Review the update
  count and all fields, including blanks, before confirming.
- Entries need account, debit and credit columns. Each line has one positive side.
  The other may be blank or zero. Lines and voucher totals must fit signed 64-bit
  centimes. Supplied third-party codes must resolve in this company. Use ISO dates,
  YYYY/MM/DD or Excel dates without a time. Missing dates use the supplied default
  or fiscal-year start. A missing journal uses the selected default (API default
  OD). The journal must exist. AN uses the same entry workflow and closing guards.
  A missing reference column retains the legacy IMP-001 value.

## Voucher identity

Legacy templates group adjacent rows by journal, date and reference. Repeat the
same description. For distinct vouchers sharing that key, fill the optional
`voucher_id` on every line with a distinct ID per voucher. An ID may interleave
with others but must have consistent headers. All rows with the same ID form
one voucher. Each repeated line is preserved and counted in full. Identical
complete vouchers under different IDs still cause the whole batch to fail.

Without IDs, a returning group, an already balanced prefix, repeated complete
line sets or a matching debit/credit pair inside a larger voucher are ambiguous.
Review ambiguous rows and supply IDs for genuine groups. No parser can infer
every intended split of an unmarked, interleaved set of lines.

Within one company and fiscal year, a committed SHA-256 of the file bytes blocks
replay, including renamed copies and changes of posting status. Each voucher also
has a SHA-256 of compact JSON containing uppercase journal, ISO date, reference,
description and sorted line tuples (account, uppercase third-party code, label,
integer debit and credit centimes). Codes are trimmed. Free text uses Unicode NFC,
collapsed whitespace and preserved case. Blank labels inherit the description.
Line multiplicity matters. Line order, worksheet metadata and grouping IDs do not.
Different descriptions, references or line content can distinguish equal amounts.
This is exact content detection, not fuzzy invoice matching.

A matching live entry, including a manual or pre-v6 entry, raises a possible
duplicate conflict. Earlier files, deleted records and changed historical content
cannot be reconstructed. From v6 onward the original identity survives draft
edits and deletions. Any conflict rejects the whole file. There is no override.

## Confirmation and recovery

Review company, year, status, rows and totals. Confirmation reads the file again
and compares the new preview. Each attempt hashes and parses one byte snapshot.
After read-only preflight, one `BEGIN IMMEDIATE` covers revalidation, duplicate
checks, guarded writes, posting, audit events and import history. Competing writers
serialize. Unique keys also enforce file and voucher identity. A failure returns
zero committed records. Correct the cause, preview and retry.

`import_batches` stores the UTC time, count, scope, file hash and operation ID.
Join that ID to `audit_log` for affected account, third-party, entry and line IDs,
and to `import_vouchers` for entry fingerprints. Master imports are company-wide
and repeatable. No user identity or historical import events are inferred.

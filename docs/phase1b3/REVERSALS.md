# Phase 1B.3 · Full accounting reversals

## Journal workflow

Select an eligible validated entry and choose **Reverse entry**. Check the number, date, journal and amount. Choose a date from the original date through the end of the same open fiscal year and give a reason. Cancel leaves the database unchanged. Confirmation posts a new validated entry. The button beside the read-only notice opens the other entry in either direction.

These are Phase 1B.3 product decisions. Statutory requirements need professional review. Only full reversals in the original company, year and journal are supported. Drafts, missing or invalid references, inactive accounts, duplicate reversals and reversing a reversal are rejected. No replacement entry is generated. Reasons are trimmed and must contain a Unicode letter or number and no NUL. The accountant is responsible for the explanation.

## Accounting and history

`Database.reverse_entry(company_id, fiscal_year_id, original_entry_id, reversal_date, reason)` returns the new entry ID. Supply an ISO calendar date (`YYYY-MM-DD`). `can_reverse_entry` is advisory. Under `BEGIN IMMEDIATE` the application rechecks eligibility, allocates the next journal number, copies the original reference, uses the reason as description and exchanges persisted integer debit and credit centimes line by line. Line numbers, accounts, third parties and labels are preserved. The normal draft posting checks run before the permanent link. Any failure rolls back the transaction, including all events.

Both entries stay validated. `Database.reversal_link(entry_id)` reads the immutable `entry_reversals` row or returns `None`. Reports continue to use posting dates. In the synthetic test, a January sale of 0.30 DZD remains visible at January 31. Its February reversal brings net balances to zero for each account and third party. Gross movement rises from 0.30 to 0.60 DZD per side.

SQLite records `entry.created`, each `entry_line.created`, `entry.validated` and one `entry.reversed` under the same operation ID. Filter Audit history by the original entry ID and the reversal event. Its after snapshot contains both IDs, reason and UTC creation time. The event carries company, fiscal year and operation ID. Actor remains NULL.

## Schema v4

Fresh databases start at v4. For an existing v0–v3 database, close writers and explicitly upgrade a **consistent isolated copy** including committed WAL data.

```sh
python -m app.migrate "/path/to/isolated-copy.db"
```

The [verified backup and rollback procedure](../phase1a3/MIGRATION.md) applies under one writer lock. Keep the sibling `.pre-v4-*.bak` for recovery at the original version. Allow space for the backup, temporary history copy and journal. The v4 step expands the log's event constraint by rebuilding only that table, checking copied records both ways and restoring its sequence, indexes and triggers. Custom inbound foreign keys to the log require review. Activation metadata, the 42 prior guards, audit protections and vouchers remain intact. No historical links or events are inferred. Repeating the upgrade is a no-op. Intermediate targets 1, 2 and 3 remain available through `--target-version`. Earlier version-aware clients reject v4. Keep legacy clients on separate copies and never edit the version to downgrade.

## Integrity boundaries

Use foreign keys and recursive triggers. SQLite restricts deletion, enforces unique endpoints and operation IDs, blocks chains, updates, deletes and conflicting replacements or upserts, and compares both line sets including nullable third parties. It checks the preceding audit events before logging the link. Only the application registers `reversal_allowed`, which permits the pending tuple during its insert. External SQL without this function fails closed. SQLite must permit application functions in triggers.

Administrators who replace functions, disable triggers, alter schema or edit files can bypass protections. The [audit trust boundaries](../phase1b2/AUDIT_TRAIL.md) still apply. Manually posted inverse entries cannot reliably be identified as reversals. Protect database and backup access.

## Windows verification

```powershell
$env:QT_QPA_PLATFORM = "offscreen"
.\.venv\Scripts\python.exe -m pytest -q -rxXs
.\.venv\Scripts\python.exe -m compileall -q app tests main.py
```

The seven strict XFAILs remain ISS-003, ISS-004, ISS-005, ISS-006, ISS-007, ISS-011 and ADD-05 in `tests/test_phase0_diagnostics.py`.

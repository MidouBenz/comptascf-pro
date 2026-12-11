# Phase 1A.3 monetary migration

## Run on an isolated copy

Use the Phase 1A.3 checkout and an existing, consistent SQLite copy. To make a test copy, use SQLite's online backup API or the SQLite shell's `.backup` command. Copying only the main file while WAL is active can omit committed vouchers. Keep the original and enough local disk space for a full backup, the rebuilt tables, temporary data and the transaction journal.

From the repository root, explicitly authorize migration of the named copy with this command.

```sh
.venv/bin/python -m app.migrate "/path/to/isolated-copy.db"
```

On Windows, use `.\.venv\Scripts\python.exe -m app.migrate "C:\review\isolated-copy.db"`. The command prints the verified backup path on success. A second run reports the current version. Desktop startup initializes an empty database, displays a migration-required message for Phase 1A.2, and rejects unsupported versions or mismatched table definitions.

## Storage and compatibility

SQLite `PRAGMA user_version = 1` identifies the current schema. The four columns are `entries.total_debit_centimes`, `entries.total_credit_centimes`, `entry_lines.debit_centimes` and `entry_lines.credit_centimes`. Each holds 0 through 9,223,372,036,854,775,807 centimes. One DZD equals 100 centimes. Each column requires a non-null SQLite integer storage class and a non-negative value. SQLite may coerce an exactly integral input to integer storage.

The public amount keys still return two-place Decimal DZD. Reports aggregate individual amounts in the engine's exact Decimal context and can exceed a single column's range. When exporting Decimal amounts of magnitude 10¹³ DZD or more, XLSX uses fixed-point text to preserve centimes. Use text cells for exact exchange of large amounts. Numeric spreadsheet input can already have lost digits.

The legacy DZD column names disappear. Older binaries and SQL integrations must use a separate pre-migration copy. Changing the version number cannot downgrade the schema. There is no reverse migration for postings created under v1.

## Checks, backup and rollback

1. The command acquires SQLite's writer lock with `BEGIN IMMEDIATE`. It checks the approved unversioned schema, all 15 guards, SQLite integrity, foreign keys, historical guard conditions, line numbers, and all four amounts. Each voucher must have at least two one-sided lines, equal debit and credit, and matching headers. Diagnostics identify the first offending record or schema object.
2. Conversion accepts a finite, non-negative legacy REAL whose decimal spelling is an exact in-range centime amount with a unique centime mapping to that float. Fractional centimes and collisions between adjacent centimes stop the migration. Precision previously lost in a float cannot be reconstructed. Reconcile rejected records against original vouchers before another attempt.
3. Under the same writer lock, a second connection takes a SQLite online backup, including committed WAL frames, to a uniquely created sibling `<filename>.pre-v1-*.bak`. The command reopens the standalone backup and checks its schema, integrity and foreign keys. Backup creation or verification failure aborts the transaction.
4. The transaction stages both tables, rebuilds them child-first on removal and parent-first on insertion, and checks converted rows in both directions. It restores primary keys, autoincrement counters, indexes and all 15 guards. It rechecks the v1 schema, database integrity, foreign keys and voucher totals before commit. A writer or blocking reader can cause a lock failure. Close competing sessions on the copy and retry.
5. Custom views, custom triggers, additional inbound foreign keys and partial or expression indexes on rebuilt tables require review. The diagnostic names the dependency. Ordinary indexes on the rebuilt tables retain their column order, collation, direction and uniqueness.

## Recovery

A failed migration rolls back data, table definitions and version metadata together. A verified backup created before a later failure remains available. Preserve the failed copy and diagnostics for investigation.

For an owner-authorized recovery, close all applications using the affected copy. Preserve the database and any matching `-wal`, `-shm` or `-journal` files together. Copy the verified `.bak` to a **new filename in an empty recovery directory**. Open that copy read-only with SQLite and run the following checks.

```sql
PRAGMA integrity_check;
PRAGMA foreign_key_check;
PRAGMA user_version;
```

Expect `ok`, zero foreign-key rows, and version `0` respectively. Use the matching Phase 1A.2 application on the recovered copy and reconcile voucher counts and reports before selecting it for use. Recovery returns to the backup snapshot. Retain subsequent v1 postings for separate reconciliation. Replacement of an active database is an owner decision.

## Independent verification

From the repository root on Windows PowerShell, with the project's dependencies installed in the virtual environment, run the following commands on the review branch.

```powershell
$env:QT_QPA_PLATFORM = "offscreen"
.\.venv\Scripts\python.exe -m pytest -q -rxXs
.\.venv\Scripts\python.exe -m compileall -q app tests main.py
```

Fixtures use temporary files and the schema captured from `phase1a2-complete` at `84ca47f`. The nine remaining strict XFAILs are ISS-001 through ISS-007, ISS-011 and ADD-05. Their assertions and descriptions are in `tests/test_phase0_diagnostics.py`.

# Phase 1B.1 · Validated entries

## Posting and review

Save a draft to continue editing or delete it while its year is open. **Validation is permanent.** The journal shows validated entries read-only in Arabic, French and English. Register PDF and Excel exports remain available. Duplicate starts a separate unsaved entry with its own identity.

`save_entry` assembles a draft and its lines inside one writer transaction. Posting and `validate_entry` recheck ownership, date, open year, active detail accounts, third parties and exact centime totals. SQLite permits only a status change at validation. It checks distinct positive line numbers, at least two one-sided lines and equal debit and credit sums against both header totals. Subtracting each line from the remaining centimes avoids integer sum overflow. A failed posting rolls back the whole save.

Schema v2 retains v1 integer centimes and the 15 Phase 1A.1 guards. Additional triggers block updates and deletes of validated headers, changes to their lines, reassignment in either direction and conflicting replacements. External writers should enable `PRAGMA foreign_keys=ON` and `PRAGMA recursive_triggers=ON` on each connection, as the desktop does. Without recursive triggers SQLite can skip delete guards during REPLACE, so v2 rejects possible key collisions and conservatively blocks inserts and updates on guarded tables with custom unique indexes in that mode. Insert headers with explicit `status='draft'`, add the lines, then update only the status. Administrators who remove or disable protections can alter the database.

## Explicit upgrade on an isolated copy

Close writers and use a consistent SQLite copy, including committed WAL data. From the repository root run the following command with the project environment active.

```sh
python -m app.migrate "/path/to/isolated-copy.db"
```

Startup creates v2 on an empty database and requests explicit migration for v0 and v1. The command checks historical records under `BEGIN IMMEDIATE`, takes a unique verified SQLite backup beside the copy, and installs v2. A v1 upgrade adds triggers and updates the version without rewriting vouchers. A v0 upgrade runs the approved centime conversion first in the same transaction. `--target-version 1` retains the v0-to-v1 path for compatibility testing. The current application requires v2.

If a check fails, use the reported record or schema object to investigate the source. The transaction rolls back both migration steps on failure. Keep the verified `.pre-v2-*.bak` and diagnostics. For authorized recovery, follow the [isolated recovery procedure](../phase1a3/MIGRATION.md#recovery) using a new filename and expect the original version (0 or 1). Use the matching application version to reconcile the recovered snapshot. Later postings require separate reconciliation.

## Windows verification

In PowerShell from the branch root with project dependencies installed, run the following commands.

```powershell
$env:QT_QPA_PLATFORM = "offscreen"
.\.venv\Scripts\python.exe -m pytest -q -rxXs
.\.venv\Scripts\python.exe -m compileall -q app tests main.py
```

ISS-001 is a passing regression. The eight strict XFAILs remain ISS-002 through ISS-007, ISS-011 and ADD-05.

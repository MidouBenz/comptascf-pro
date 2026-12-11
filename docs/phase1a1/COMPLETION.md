# Phase 1A.1 — Database Integrity & Protection

Status: implementation candidate, pending Windows verification and owner approval. Baseline: phase0-audit-complete (`b1d48d0939f9478403231258399febf4176530c5`, archive comment). Original archive and live database were not modified. No original Git history or live database was provided.

## Scope and evidence

- ISS-008: canonical calendar dates validated at API and SQLite trigger levels for entries and fiscal years; entry-list date ranges validated.
- ISS-009: draft/validated status enforced at API and SQLite trigger levels.
- ISS-012: company deletion blocked if any entry or closed fiscal year exists; fiscal-year deletion blocked if closed or referenced by entries. Empty/open companies with no entries can still be deleted. Entry deletion/lifecycle protection remains Phase 1B.
- ADD-01: used accounts cannot become summary accounts or be removed; line account lookup is constrained to the entry's company by triggers.
- ADD-03: existing entry updates require matching company and fiscal year; journal and non-null third-party ownership are checked, including SQL triggers.
- ADD-08: stale/non-numeric active company/year settings are repaired and saved. If no company has a fiscal year, the existing zero-year fallback remains.
- Entry saving and selected destructive operations now use BEGIN IMMEDIATE and rollback on failure; sequence allocation inside save is serialized. No concurrency stress test was run, so ADD-12 is not closed.
- 15 additive SQLite triggers installed transactionally on open, not table rebuilds. Existing stored rows are not rewritten or retroactively repaired. Legacy invalid records can fail subsequent edits. Full composite FKs, schema versioning, migration, master-data account linkage, exact-money conversion and durable backup/restore are deferred. Direct entry deletion, status reversal, closing atomicity, tiers-required enforcement, and regulatory compliance are NOT solved by this phase.
- Dossier deletion UI handles blocked deletions. Full Windows GUI behavior is unverified.

## Test results

`python -m pytest -v -rxXs`: 21 passed, 10 strict xfailed (known unresolved defects), 3 skipped (Qt unavailable), 0 failed. Five formerly expected-failing diagnostics are now normal passing tests. Ten new tests cover stale context, isolation, SQL guards, dates, rollback, closed-year deletion, additive installation, demo/closing smoke and permitted empty-company deletion. Existing Qt-dependent tests retain assertions, with imports moved into the relevant tests to allow headless core runs. `python -m compileall -q app tests main.py` succeeded. All tests use isolated synthetic databases. No production data or Windows runtime was tested.

## Stop condition

Do not deploy against the live accounting database. Do not proceed to Phase 1A.2 before Windows verification and approval. Additive guards do not replace the versioned, validated migration in Phase 1A.3 or the entry lifecycle and backup work in later phases.

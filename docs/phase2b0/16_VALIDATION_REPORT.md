# 16 · Validation report | 12 December 2026

**Scope.** Documentation only on `phase2b0-compliance-architecture`. Read `AGENTS.md`. The provided checkout was older (`29e086b`). A clean separate worktree was created from fetched `phase2a-complete`, identical to `origin/main` at `c3f4096bbff55628ca58c14c9f661d585719d218`. `phase1-complete` resolves to `7dbcad9625a79f0766909c2d32ed3e24b440b758`. Only the 13 Phase 2A documents differ between the tags. No owner database was opened. Work used the existing virtual environment packages and disposable files.

## Executed baseline

```sh
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q -rxXs
.venv/bin/python -m compileall -q app tests main.py
```

|Platform|Result|
|---|---|
|Linux cloud, Python 3.12.14, SQLite 3.53.1, pytest 9.2.0, PySide6 6.12.1|434 passed, 1 xfailed in 22.76 s, no unexpected failures, skips or XPASS. Both commands exited 0. Compilation passed.|
|Windows|Not run. No claim about Windows regressions, installer, password library, ACLs, locks or recovery. Require separate verification on supported Windows targets.|

The sole strict XFAIL remains `tests/test_phase0_diagnostics.py::test_iss011_bilan_handles_all_scf_balance_sheet_classes`. No test or marker was changed. A fresh `Database` at a temporary path returned `PRAGMA user_version` 7 and 109 triggers. SHA-256 of UTF-8 trigger SQL joined with a single LF in name order was `4b9a06c2ba1d6aceaabd71c11968d5b3bd582b7eba5cc0b447b8b936102c7ee2`. No production migration. Existing tests use isolated migration fixtures.

### Focused observations, separate from future acceptance

On another temporary database create Atlas A and Atlas B, seed both charts and default journals, create matching 2026 calendar years and save one validated OD D512 C101 each on 21 January with references A and B respectively. No other vouchers. Call `get_grand_livre`, `get_trial_balance` and `get_dashboard_kpis` with each pair.

|Company argument|Year owner|Ledger groups|Trial period debit DZD|KPI treasury DZD|
|---|---|---:|---:|---:|
|A|A|2|10.01|10.01|
|A|B|2|99.07|99.07|
|B|A|2|10.01|10.01|
|B|B|2|99.07|99.07|

Both mixed pairs succeeded, confirming G01 at the direct API. No ordinary UI route is asserted. The sample contained 334 `audit_log` rows with zero non-null actors, consistent with G28. The earlier 186-event sample belongs to Phase 2A. No fixes or proposed acceptance cases were implemented.

## Evidence reviewed

* Read [Phase 2A](../phase2a/) 01–13, including the full chart inventory (154 rows), mapping proposal (79 records), scenarios, register and decree supplement. Compared Phase 0 issue and roadmap history with the tagged code. Retained every G01–G44 ID and severity (6 critical, 30 high, 7 medium, 1 low). No reclassification or blanket statutory finding.
* Followed `main.py`, `MainWindow` and views through database, report and export calls. Inspected schema and generated guards, posting and inverse, audit writer/authorizer and append contracts, closing revision and opening checks, Excel revalidation and history, migration, snapshots, maintenance and restoration. Checked related regression contracts including NULL actor, rollback, backup interruption, G50 and mandatory parties. See 01, 03, 06, 08–11 for path-level evidence.
* Inherited primary-text review of Law 07-11, Executive Decree 08-156, Order of 26 July 2008 in JO 19 of 25 March 2009 and Executive Decree 09-110 from [Phase 2A 02](../phase2a/02_REGULATORY_SOURCES.md) and [13](../phase2a/13_COMPUTERIZED_ACCOUNTING_COMPLIANCE.md). Those original issues were not supplied again. The restricted host list did not include JORADP. No repeated external retrieval attempts. Current consolidation, SCF-04, implementing orders and professional readings remain provisional.
* Directly reviewed the relevant French printed provisions in the three supplied PDFs below, including article continuations. Verification means text in those copies, without independent authentication or assurance of current consolidation. Page numbers in [02](02_REGULATORY_REQUIREMENTS_MATRIX.csv) are printed JO pages. No PDF is committed.

|Supplied issue and review focus|SHA-256|
|---|---|
|Law 25-17 of 14 December 2025, JO 88 of 31 December 2025, pp43, 49–51, 53, 61. LF 2026 arts 58, 72–74, 81–82, 109|`e95ac0ca486683d940a56a679b5b7c3875f1bb08f98a78be94a60c93e4b37a7c`|
|Law 18-07 of 10 June 2018, JO 34 pp10–20, especially scope, principles, formalities, rights, security, transfers and transition|`cbf0bd7062b156dce994e5528526e3a1040f84812dbac7f2574be66c75f6042b`|
|Law 25-11 of 24 July 2025, JO 48 pp14–18, arts 1–8, especially added Title V chapters and distinct Title V bis|`8363cc877a3a2eea6797b115e007aac326226d628c3feb7c2059f29807b35efe`|

**Date finding.** Article 109 names CTCA 51 bis and CPF 20 ter and 51 sexies introduced by arts 58, 74 and 81, which “prennent effet, à compter du 1er janvier 2027”. It does not list art 82. Article 74 3-B requires delivery “à la date de la première intervention sur place” according to ministerial specifications. No official technical format was verified. See F01–F12 for conditions and open decisions.

## Documentation checks

The review set contains 14 Markdown documents and two UTF-8 CSVs. Checked the exact 16 requested names, relative links, table column counts, unique keys and nonempty fields in 44 requirements rows and 44 permission rows, stage and test references, all 44 gap IDs against the register and the scoped Git diff. The proposed controls and [acceptance plan](14_ACCEPTANCE_TEST_PLAN.md) remain unexecuted. Application files, dependency list, existing tests, schema v7 and Phase 2A are unchanged. The PR is for independent review only. No certification or implementation approval follows from these results.

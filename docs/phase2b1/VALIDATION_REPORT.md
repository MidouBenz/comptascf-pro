# Phase 2B.1 · Validation for independent review

## Revision and scope

On 12 December 2026 the cloud checkout initially held `29e086b`. Fetched the private origin and verified that `main`, `phase2b0-complete` and the new branch's initial HEAD all resolved to `a2e18adb5631c243d9dc1fae5361963cbe15a0be`. Work is on `phase2b1-company-isolation`. Only synthetic fixtures in memory and temporary directories were used. No live accounting database was opened.

## Independent G01 reproduction before editing application code

Create Atlas A and Atlas B in a new database. Seed both charts and default journals. Give each a calendar year labeled 2026. In each local OD journal post one validated entry on 21 January, D512 C101, with a distinct reference. Use 1,001 centimes for A and 9,907 for B. Call `get_grand_livre(c, y)`, `get_trial_balance(c, y)` and `get_dashboard_kpis(c, y)` on all four pairs.

|Company|Year owner|Baseline ledger groups / reference|Baseline period debit|Baseline treasury|After change|
|---|---|---|---:|---:|---|
|A|A|2 / A|10.01|10.01|Unchanged|
|A|B|2 / B|99.07|99.07|ContextError on all three|
|B|A|2 / A|10.01|10.01|ContextError on all three|
|B|B|2 / B|99.07|99.07|Unchanged|

The engine read year-only lines separately from company metadata. The KPI path also counted the year alone. These results establish G01 at the API. No ordinary UI exploit is inferred. See [contracts and limits](COMPANY_ISOLATION.md) and the [56-group inventory](CONTEXT_COVERAGE_MATRIX.csv). Matrix test references are relative to `tests/`. They identify regression anchors for each group, including shared controls and unchanged administrative paths. The inventory is a source review, not a measured line-coverage percentage.

## Authorized G50 contract change

The owner explicitly approved changing **only** the invalid-ID assertion in `tests/test_phase1e2_g50.py::test_empty_missing_drafts_and_unrelated_books`. The call `get_g50_summary(-1, 1)` now must raise `ContextError` with key `err_context`. The previous assertion required an empty financial report. Every valid-context assertion, monthly VAT carryforward check and monetary formula is preserved. The UI represents a yearless dossier explicitly. The no-selection regression instruments the report methods and calendar helper and verifies zero calls in Arabic, French and English. No other existing test file, marker or expected failure changed.

## Linux cloud results

Python 3.12.14, SQLite 3.53.1, PySide6 6.12.1, pytest 9.2.0. Executed from the repository root.

```sh
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q -rxXs
.venv/bin/python -m compileall -q app tests main.py
```

|Run|Passed|Strict XFAIL|Failed / skipped / XPASS|
|---|---:|---:|---|
|Approved baseline before edits, 22.50 s|434|1|0 / 0 / 0|
|Dedicated isolation suite, 2.65 s|15|0|0 / 0 / 0|
|Final full suite, 25.13 s|449|1|0 / 0 / 0|

Both final commands exited 0. The only strict XFAIL is ISS-011, `test_iss011_bilan_handles_all_scf_balance_sheet_classes`. All 434 original passing cases passed with the one authorized stricter expectation above. The 15 new tests are in `tests/test_phase2b1_company_isolation.py`.

* The independent pair tests include a prior A year with 7.23 DZD and a second posting per period. They check actual account labels, balances, treasury, sales, VAT, ledger references and counts. Both swapped directions, invalid types, absent keys, unknown years, nested helpers and filtered empty results are covered.
* Failed mutations compare freshly opened SQLite snapshots of schema and every stored row including sequences, audit tokens, events, entry values and import tables. A successful next entry retains number OD-2026-0002. Valid posting, inverse and generated AN remain scoped. In WAL mode another connection posts between Bilan and the remaining dashboard reads. All figures in that dashboard stay at 10.01 and one entry. The next report sees 18.01.
* Import cases cover invalid scope before file access, changed and cross-connection previews, duplicate rejection, correct posting and master imports. Existing suites cover voucher multiplicity, precision, late faults, concurrent imports and controlled closing races.
* Offscreen Qt covers invalid saved preferences, switching years, no-year navigation, editor reset, stale modal confirmations and both export formats. Workbook readback confirms the Atlas A heading, local bank label and 10.01 without 99.07. Renaming a company from a second connection during file selection blocks export until refresh. Existing G50 tests compare actual displayed, PDF and workbook values.
* With A selected, backup and restore preserved both companies and all stored values. The restored dashboard shows 10.01 and 99.07 respectively. Migration regressions use disposable legacy fixtures. No production migration is needed.

## Independent reconciliation

`test_demo_and_guards` seeds the approved demonstration at a temporary path. It compares the retained report outputs to fixed expectations and independently groups posted integer centimes, splitting opening journals from movements, netting codes for closing sides and reconstructing the two statement sides from the fixture's exact accounts. All differences are zero.

|Measure|Debit / assets (DZD)|Credit / liabilities and equity (DZD)|
|---|---:|---:|
|Opening|2,200,000.00|2,200,000.00|
|Period|4,307,000.00|4,307,000.00|
|Closing|4,069,000.00|4,069,000.00|
|Bilan|3,321,200.00|3,321,200.00|

Net income is **202,200.00 DZD** in both TCR and the independent class 6/7 check. The fixture check establishes continuity only. ISS-011 and the other statement issues remain open.

Fresh databases before and after returned `PRAGMA user_version = 7` and **109 triggers**. SHA-256 of UTF-8 trigger SQL in name order joined by one LF matched in both runs and the approved report, `4b9a06c2ba1d6aceaabd71c11968d5b3bd582b7eba5cc0b447b8b936102c7ee2`. Trigger generators, schema definitions, SCF seed, money storage, migration and backup code are unchanged.

## Windows independent verification

**Windows was not run.** Use a disposable checkout of the draft PR head on a supported Windows machine. Verify the parent against the approved SHA above. Use an isolated Python 3.12 environment and the project dependencies. Do not launch the application against a real dossier.

```powershell
git rev-parse HEAD HEAD^1 phase2b0-complete
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:QT_QPA_PLATFORM = "offscreen"
.\.venv\Scripts\python.exe -m pytest -q tests/test_phase2b1_company_isolation.py
.\.venv\Scripts\python.exe -m pytest -q -rxXs
.\.venv\Scripts\python.exe -m compileall -q app tests main.py
```

Confirm the same counts, only ISS-011, exit code zero for each command, exact demo amounts and trigger digest. Record Python, Qt and SQLite versions and investigate any differences in file locks, PDF output or recovery before approval. Review remains pending. No authentication, grants, attribution, official adapter, statutory certification or release decision is included.
